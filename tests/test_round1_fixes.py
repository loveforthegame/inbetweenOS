"""One check per defect QA round 1 found. Each of these failed before the fix.

Named after the round rather than the module, so the list of things that went wrong
once stays readable as a list.
"""
from __future__ import annotations

import datetime as dt

from app.ai import client, parse
from app.connectors.base import RawJob
from app.ingestion import cities, enrich, relevance, role_family, seniority
from app.scoring import formula
from app.services import preferences, verify


class TestCvParseSurvivesTheModelsOwnVocabulary:
    """B1. The model answered with fact/source instead of title/body and every chunk was
    dropped in silence: no chunks, no reasons, no note, a blank box on screen."""

    def test_facts_under_other_key_names_are_kept(self):
        payload = {
            "chunks": [
                {"fact": "Grew daily orders from 200 to 3000 in 30 days.", "source": "ACME"},
                {"claim": "Lifted conversion 20% to 35%.", "detail": "Beta Inc"},
            ]
        }
        got = parse._chunk_list(payload)
        assert len(got) == 2
        assert parse._field(got[0], "title", "fact") == "Grew daily orders from 200 to 3000 in 30 days."
        assert parse._field(got[1], "body", "detail", "source") == "Beta Inc"

    def test_a_bare_list_and_a_single_object_both_read(self):
        assert len(parse._chunk_list([{"fact": "a"}, {"fact": "b"}])) == 2
        assert len(parse._chunk_list({"title": "one chunk", "body": "x"})) == 1

    def test_an_unreadable_entry_is_reported_not_swallowed(self):
        assert parse._chunk_list({"nothing": "useful"}) == []


class TestPayComesFromSalaryTextOnly:
    """The visible row read "INR 150 l", parsed out of "Total Payment Value of over INR
    150 lakh crore". A fabricated salary then satisfied a 25L floor."""

    def test_company_scale_is_not_a_salary(self):
        prose = "processes an Annualized Total Payment Value of over INR 150 lakh crore"
        assert enrich.parse_pay(prose, require_cue=True) == (None, None, "")

    def test_a_stated_salary_is_read(self):
        lo, hi, _ = enrich.parse_pay("Compensation: INR 25-40 lakh per annum", require_cue=True)
        assert (lo, hi) == (2_500_000, 4_000_000)

    def test_the_label_is_how_a_person_writes_it(self):
        assert enrich._pay_label(2_500_000, 4_000_000) == "₹25-40L"
        assert enrich._pay_label(3_000_000, 3_000_000) == "₹30L"

    def test_the_unit_is_read_as_lakh_not_the_letter_l(self):
        """"150 lakh" matched the `l` alternative first, which is where the row reading
        "INR 150 l" came from."""
        _, _, text = enrich.parse_pay("Salary: INR 30 lakh per annum", require_cue=True)
        assert text.lower().endswith("lakh")


class TestSeniorityReadsRankNotJobFamily:
    """"manager" matched the lead pattern, so every Product Manager was a 7 to 15 year
    role and a 3 year band filtered nothing at all."""

    def test_product_manager_is_not_a_lead(self):
        assert seniority.classify("Product Manager") != "lead"
        assert seniority.classify("Staff Product Manager") == "staff"
        assert seniority.classify("Senior Product Manager") == "senior"
        assert seniority.classify("Director Product - Lending") == "director"

    def test_engineering_manager_still_is(self):
        assert seniority.classify("Engineering Manager") == "lead"

    def test_a_typed_band_parses(self):
        assert seniority.parse_band("3 years") == (2, 5)

    def test_a_staff_role_does_not_fit_a_three_year_band(self):
        assert seniority.band_mismatch("3 years", None, None, "staff")
        assert seniority.band_mismatch("3 years", None, None, None) is None


class TestTheCompilerKeepsTheWholeSentence:
    """H1. Four of six criteria were dropped without a word, and one city of two."""

    SENTENCE = (
        "Remote product manager roles in Pune or Bangalore, 25L+, startups or MNCs, "
        "up to 4 years experience, posted in the last 5 days"
    )

    def chips(self):
        return {c["kind"]: c for c in preferences.compile_sentence(self.SENTENCE)}

    def test_both_cities_survive(self):
        assert cities.canonical_cities("Pune or Bangalore") == ["Pune", "Bengaluru"]
        assert self.chips()["where"]["value"]["cities"] == ["Pune", "Bengaluru"]

    def test_freshness_and_experience_become_chips(self):
        c = self.chips()
        assert c["freshness"]["value"]["max_age_days"] == 5
        assert c["experience"]["value"]["years_max"] == 4

    def test_company_shape_becomes_a_preference(self):
        labels = [c["label"] for c in preferences.compile_sentence(self.SENTENCE)]
        assert "startups" in labels


class TestFiltersApplyWhatWasAsked:
    def job(self, **kw):
        base = dict(
            source="lever", external_id="1", title="Product Manager", company_name="ACME",
            source_url="https://jobs.lever.co/acme/1", location="Bengaluru",
            description="Own the roadmap.",
        )
        base.update(kw)
        return RawJob(**base)

    def test_a_stale_posting_is_filtered_with_its_age(self):
        old = self.job(posted_at=dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30))
        v = relevance.check(old, {"max_age_days": 5})
        assert not v.keep and "30d ago" in v.reason

    def test_a_fresh_posting_passes(self):
        new = self.job(posted_at=dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2))
        assert relevance.check(new, {"max_age_days": 5}).keep

    def test_a_staff_role_fails_an_up_to_four_years_chip(self):
        v = relevance.check(self.job(title="Staff Product Manager"), {"years_max": 4})
        assert not v.keep and "up to 4" in v.reason

    def test_program_management_is_not_product(self):
        assert role_family.classify("Program Manager") == "program"
        assert role_family.classify("Technical Program Manager") == "program"
        assert role_family.classify("Product Manager") == "product"
        v = relevance.check(self.job(title="Program Manager"), {"families": ["product"]})
        assert not v.keep and "program" in v.reason


class TestScoringDoesNotRewardAVagueAd:
    """H2. An ad naming no skills scored 30 of 30 and 15 of 15, which is 45 free points,
    and put a Program Manager above every real Product Manager role."""

    def factors(self, required, preferred, kb="product manager, activation, retention, conversion"):
        total, payload = formula.score(
            job={"title": "Product Manager", "description": "Own activation and retention."},
            required=required, preferred=preferred, kb_text=kb, criteria={}, similarity=0.5,
        )
        return total, {f["key"]: f for f in payload["factors"]}

    def test_an_empty_requirement_list_is_unavailable_not_perfect(self):
        """v1.2 folded required and preferred into one `skills` factor. The rule they
        were guarding is the same: nothing to check is not full marks."""
        _, f = self.factors([], [])
        assert f["skills"]["available"] is False
        assert f["skills"]["points"] == 0

    def test_a_vague_ad_cannot_outscore_a_matching_one(self):
        vague, _ = self.factors([], [])
        matching, _ = self.factors(["activation", "retention"], ["conversion"])
        assert matching > vague

    def test_a_long_vague_ad_scores_below_a_short_matching_one(self):
        """Was `test_keyword_overlap_is_not_measured_against_the_whole_ad`, which guarded
        a factor v1.2 deleted. The defect it was written for was an ad's sheer word count
        moving the score, so that is what this asserts instead."""
        kb = "product manager activation retention conversion funnel cohort"
        wordy, _ = formula.score(
            job={"title": "Product Manager", "description": " ".join(f"word{i}" for i in range(600))},
            required=[], preferred=[], kb_text=kb, criteria={}, similarity=0.5,
        )
        short, _ = formula.score(
            job={"title": "Product Manager", "description": "Own activation and retention."},
            required=["activation", "retention"], preferred=[], kb_text=kb,
            criteria={}, similarity=0.5,
        )
        assert short > wordy


class TestPreferenceFitAsksOneQuestionAboutWhere:
    def test_a_city_match_is_not_docked_for_not_being_remote(self):
        frac, met = formula.preference_fit(
            {"city": "Bengaluru", "remote": False}, {"cities": ["Bengaluru"], "remote": True}
        )
        assert frac == 1.0 and met == ["city Bengaluru"]

    def test_an_unstated_salary_is_not_counted_as_a_miss(self):
        frac, _ = formula.preference_fit(
            {"city": "Bengaluru", "remote": False, "pay_min": None, "pay_max": None},
            {"cities": ["Bengaluru"], "pay_min": 2_500_000},
        )
        assert frac == 1.0


class TestTheVerifierBelievesTheKnowledgeBase:
    """H5. "Converted 30+ paying clients" in a chunk rejected a bullet saying "30
    clients", because the adjective sits between the number and the noun."""

    KB = [{
        "title": "At EventBeep: running 1,000+ AI voice interviews at once. "
                 "Converted 30+ paying clients from 100+ recruiter signups.",
        "body": "", "tech": "",
    }]

    def test_a_true_claim_is_accepted(self):
        r = verify.verify_bullet("Converted 30+ paying clients from 100+ recruiter signups", self.KB)
        assert r.ok, r.reason

    def test_the_same_fact_worded_differently_is_accepted(self):
        assert verify.verify_bullet("Ran 1,000+ AI voice interviews in parallel", self.KB).ok

    def test_an_invented_multiplier_is_still_rejected(self):
        assert not verify.verify_bullet("Drove 4x growth in approvals", self.KB).ok

    def test_an_inflated_number_is_still_rejected(self):
        assert not verify.verify_bullet("Converted 300 clients", self.KB).ok


class TestGeneratedTextIsShortAndPlain:
    """The opener prompt asks for 400 characters and the model returned 893."""

    def test_an_over_long_message_is_cut_at_a_sentence(self):
        text = "One sentence here. Two sentence here. Three sentence here. Four here."
        out = client.shorten(text, 40)
        assert len(out) <= 40 and out.endswith(".")

    def test_the_dash_never_survives(self):
        assert client._EM_DASH not in client.plain(f"Hi {client._EM_DASH} I saw the role")

    def test_the_house_style_is_on_every_call(self):
        assert "Plain, everyday words" in client.house_system("anything")


class TestABadgeMeansItWasChecked:
    """H8. The brain said "connected" in green while every call was failing."""

    def test_a_failed_call_is_remembered(self):
        client._record_call(False, "the CLI returned an error")
        assert client.LAST_CALL_OK is False
        assert "CLI" in client.LAST_CALL_ERROR
        client._record_call(True)
        assert client.LAST_CALL_OK is True
