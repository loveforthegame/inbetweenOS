"""The deterministic half: compile, filter, dedupe, flag, score, ladder, bump.

None of this asks a model, so all of it is testable without one.
"""
from __future__ import annotations

import datetime as dt

import pytest

from app.ingestion import cities, dedupe, enrich, flags, relevance, role_family, seniority
from app.scoring import explain, formula
from app.services import applications, preferences, verify


class TestGoalSentenceCompiles:
    S = "find product and dev roles in Bangalore, 25L+, no service companies, startups preferred"

    def chips(self, sentence=None):
        return {c["kind"]: c for c in preferences.compile_sentence(sentence or self.S)}

    def test_role_families(self):
        assert set(self.chips()["role"]["value"]["families"]) == {"product", "software"}

    def test_city_is_canonical(self):
        assert self.chips()["where"]["value"]["cities"] == ["Bengaluru"]

    def test_pay_becomes_rupees(self):
        assert self.chips()["pay"]["value"]["min"] == 2_500_000

    def test_exclusion_and_preference_do_not_collide(self):
        c = self.chips()
        assert "service companies" in c["exclude"]["value"]["term"]
        assert "startups" in c["prefer"]["value"]["term"]

    def test_remote_means_remote(self):
        c = self.chips("remote product roles, 30L+")
        assert c["where"]["value"]["remote"] is True
        assert "relocation" not in c

    def test_relocation_is_its_own_chip(self):
        c = self.chips("remote product roles, open to relocation")
        assert c["relocation"]["value"]["enabled"] is True

    def test_a_sentence_with_no_filters_returns_nothing_rather_than_guessing(self):
        assert preferences.compile_sentence("hello there") == []


class TestSeniority:
    @pytest.mark.parametrize("text,expected", [
        ("3-5 years of experience", (3, 5)),
        ("at least 8 years of experience", (8, None)),
        ("9+ years", (9, None)),
        ("we want great people", (None, None)),
    ])
    def test_years(self, text, expected):
        assert seniority.parse_years(text) == expected

    def test_band_mismatch_is_a_sentence(self):
        msg = seniority.band_mismatch("2-5 years", 9, None)
        assert msg == "asks 9+ yrs, your band is 2-5"

    def test_within_slack_is_kept(self):
        assert seniority.band_mismatch("2-5 years", 6, None) is None

    def test_an_unstated_band_never_filters(self):
        assert seniority.band_mismatch("", 12, None) is None


class TestRelevanceAtTheDoor:
    CRITERIA = {
        "families": ["product"], "cities": ["Bengaluru"], "remote": False,
        "relocation": False, "pay_min": 2_500_000, "exclude": ["service companies"], "prefer": [],
    }

    def test_a_matching_job_survives(self, raw_job):
        job = raw_job(title="Product Manager, Payments", location="Bengaluru, India",
                      description="3-5 years of experience in payments")
        assert relevance.check(job, self.CRITERIA, experience_band="2-5 years").keep

    def test_the_users_own_chip_is_checked_first(self, raw_job):
        job = raw_job(title="Product Manager", company_name="Acme Service Companies Ltd")
        v = relevance.check(job, self.CRITERIA)
        assert not v.keep and v.reason.startswith("your chip")

    def test_a_wrong_family_says_which_family_it_read(self, raw_job):
        job = raw_job(title="Senior Backend Engineer", location="Bengaluru")
        v = relevance.check(job, self.CRITERIA)
        assert not v.keep and "software" in v.reason

    def test_a_wrong_city_names_both_places(self, raw_job):
        job = raw_job(title="Product Manager", location="Pune, India")
        v = relevance.check(job, self.CRITERIA)
        assert not v.keep and "Pune" in v.reason and "Bengaluru" in v.reason

    def test_unstated_pay_is_never_a_reason_to_hide(self, raw_job):
        job = raw_job(title="Product Manager", location="Bengaluru", description="great team")
        assert relevance.check(job, self.CRITERIA).keep

    def test_remote_from_abroad_needs_the_relocation_chip(self, raw_job):
        criteria = {**self.CRITERIA, "cities": [], "remote": True}
        job = raw_job(title="Product Manager", location="Remote, United States")
        assert not relevance.check(job, criteria).keep
        assert relevance.check(job, {**criteria, "relocation": True}).keep

    def test_every_rejection_is_a_readable_sentence(self, raw_job):
        for job in [
            raw_job(title="Senior Backend Engineer"),
            raw_job(title="Product Manager", location="Chennai"),
            raw_job(title="Product Manager", company_name="Big Service Companies"),
        ]:
            v = relevance.check(job, self.CRITERIA)
            assert not v.keep
            assert v.reason and v.reason[0].islower() and len(v.reason) > 12


class TestQualityFlags:
    def test_an_agency_repost_is_named(self, raw_job):
        f = flags.agency_repost(raw_job(company_name="TalentBridge Staffing"))
        assert f and "agency repost" in f.reason

    def test_our_client_without_a_name_is_an_agency_tell(self, raw_job):
        f = flags.agency_repost(raw_job(company_name="Acme Corp",
                                        description="Our client, a leading MNC, is hiring."))
        assert f and "our client" in f.reason

    def test_a_ghost_job_counts_the_reposts(self, raw_job):
        f = flags.ghost_job(raw_job(), repost_count=3)
        assert f and "3x" in f.reason

    def test_a_stale_posting_states_its_age(self, raw_job):
        old = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=60)
        f = flags.expired(raw_job(posted_at=old))
        assert f and "60 days ago" in f.reason

    def test_a_fresh_posting_is_not_flagged(self, raw_job):
        fresh = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)
        assert flags.expired(raw_job(posted_at=fresh)) is None


class TestDedupe:
    def test_the_same_role_from_three_sources_becomes_one(self, raw_job):
        rows = [
            raw_job(source="naukri", title="Sr. Software Engineer II",
                    company_name="Razorpay Software Pvt Ltd", location="Bangalore",
                    source_url="https://naukri/1"),
            raw_job(source="greenhouse", title="Senior Software Engineer 2",
                    company_name="Razorpay", location="Bengaluru",
                    source_url="https://boards.greenhouse.io/razorpay/1",
                    apply_url="https://boards.greenhouse.io/razorpay/1/apply"),
            raw_job(source="gmail", title="Senior Software Engineer II",
                    company_name="Razorpay", location="Bengaluru, India",
                    source_url="https://linkedin/1"),
        ]
        kept, dupes = dedupe.collapse(rows)
        assert len(kept) == 1 and dupes == 2

    def test_the_company_board_wins_over_an_aggregator(self, raw_job):
        rows = [
            raw_job(source="naukri", source_url="https://naukri/1"),
            raw_job(source="greenhouse", source_url="https://gh/1"),
        ]
        kept, _ = dedupe.collapse(rows)
        assert kept[0].source == "greenhouse"

    def test_an_apply_link_is_never_lost_in_a_collapse(self, raw_job):
        rows = [
            raw_job(source="greenhouse", source_url="https://gh/1"),
            raw_job(source="naukri", source_url="https://naukri/1", apply_url="https://apply/1"),
        ]
        kept, _ = dedupe.collapse(rows)
        assert kept[0].apply_url == "https://apply/1"

    def test_two_genuinely_different_roles_stay_two(self, raw_job):
        rows = [
            raw_job(title="Product Manager", source_url="https://x/1"),
            raw_job(title="Senior Backend Engineer", source_url="https://x/2"),
        ]
        kept, dupes = dedupe.collapse(rows)
        assert len(kept) == 2 and dupes == 0


class TestEnrichment:
    def test_pay_in_lakhs_becomes_rupees(self):
        lo, hi, text = enrich.parse_pay("Compensation: Rs 28-35 LPA")
        assert (lo, hi) == (2_800_000, 3_500_000) and text

    def test_a_posting_with_no_pay_gets_none_not_zero(self):
        assert enrich.parse_pay("a great salary") == (None, None, "")

    def test_required_and_preferred_split(self):
        req, pref = enrich.requirements(
            "Requirements\n- Python\n- Postgres\nNice to have\n- Kubernetes\n"
        )
        assert "python" in req and "postgres" in req
        assert "kubernetes" in pref and "kubernetes" not in req

    def test_a_startup_signal_is_read_from_the_ad(self, raw_job):
        job = enrich.enrich(raw_job(description="We are a Series A startup building payments."))
        assert job.is_startup is True


class TestCities:
    @pytest.mark.parametrize("text,expected", [
        ("Bangalore", "Bengaluru"), ("Gurgaon", "Delhi NCR"), ("Bombay", "Mumbai"),
        ("Berlin", None),
    ])
    def test_canonical(self, text, expected):
        assert cities.canonical_city(text) == expected

    def test_describe_is_one_string_for_the_whole_ui(self):
        assert cities.describe("Bangalore, hybrid") == "Bengaluru, hybrid"
        assert cities.describe("Remote, India") == "Bengaluru" or "Remote" in cities.describe("Remote, India")


class TestRoleFamily:
    @pytest.mark.parametrize("title,expected", [
        ("Product Manager, Payments", "product"),
        ("Machine Learning Engineer", "ai-ml"),
        ("Senior Backend Engineer", "software"),
        ("Site Reliability Engineer", "devops"),
        ("Data Engineer", "data"),
        ("Chief Happiness Officer", None),
    ])
    def test_classify(self, title, expected):
        assert role_family.classify(title) == expected


class TestScoreExplains:
    def test_the_summary_names_the_strongest_and_weakest(self):
        _, factors = formula.score(
            job={"title": "PM", "description": "payments upi product"},
            required=["payments", "upi"], preferred=["ledger"],
            kb_text="payments upi product experimentation", criteria={}, similarity=0.7,
        )
        s = explain.why_summary(factors)
        assert "Strongest on" in s and "Weakest on" in s

    def test_here_because_only_cites_recorded_evidence(self):
        _, factors = formula.score(
            job={"title": "PM", "description": "payments"},
            required=["payments"], preferred=[], kb_text="payments",
            criteria={}, similarity=0.7,
        )
        line = explain.here_because(factors, {"posted_days": 2})
        assert line.startswith("here because:")
        assert "payments" in line

    def test_no_evidence_still_produces_an_honest_line(self):
        _, factors = formula.score(
            job={"title": "x", "description": ""}, required=[], preferred=[],
            kb_text="", criteria={}, similarity=None,
        )
        assert explain.here_because(factors, {}).startswith("here because:")


class TestTheOneBump:
    def _card(self, db, user, days_quiet):
        row, _ = applications.log_application(db, user, title="PM", company_name="Razorpay")
        row.applied_at = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days_quiet)
        row.last_contact_at = row.applied_at
        db.flush()
        return row

    def test_not_due_before_day_four(self, db, user):
        assert applications.bump_state(self._card(db, user, 2))["due"] is False

    def test_due_at_day_five(self, db, user):
        assert applications.bump_state(self._card(db, user, 5))["due"] is True

    def test_the_draft_is_under_two_hundred_characters(self, db, user):
        row = self._card(db, user, 5)
        d = applications.draft_bump(db, user, row.id)
        assert d["chars"] <= applications.BUMP_MAX_CHARS

    def test_a_second_bump_is_impossible(self, db, user):
        row = self._card(db, user, 5)
        d = applications.draft_bump(db, user, row.id)
        applications.mark_bump_sent(db, user, row.id, d["text"])
        with pytest.raises(ValueError):
            applications.mark_bump_sent(db, user, row.id, d["text"])
        with pytest.raises(ValueError):
            applications.draft_bump(db, user, row.id)

    def test_a_reply_closes_the_bump_window(self, db, user):
        row = self._card(db, user, 9)
        applications.record_reply(db, user, row.id)
        assert applications.bump_state(row)["due"] is False

    def test_an_over_long_bump_is_refused(self, db, user):
        row = self._card(db, user, 5)
        with pytest.raises(ValueError):
            applications.mark_bump_sent(db, user, row.id, "x" * 201)


class TestVerifyGate:
    CHUNKS = [{"id": 1, "title": "Go billing service",
               "body": "Rebuilt the billing pipeline as Go services.", "tech": "Go Postgres gRPC"}]

    def test_a_thousands_separator_does_not_fail_a_true_claim(self):
        chunks = [{"id": 1, "title": "Scale", "body": "Served 16181 requests per second.", "tech": ""}]
        assert verify.verify_bullet("Served 16,181 requests per second on the billing path", chunks).ok

    def test_currency_claims_are_checked(self):
        assert not verify.verify_bullet("Owned a $4M budget", self.CHUNKS).ok

    def test_reframing_without_new_facts_is_allowed(self):
        assert verify.verify_bullet("Rebuilt billing as Go services on Postgres", self.CHUNKS).ok


class TestChipMatchingIsPrecise:
    """A chip term must match the plural it was typed as, and nothing wider. Getting
    this wrong once already truncated 'service companies' to 'service'."""

    @pytest.mark.parametrize("term,text,expected", [
        ("service companies", "Acme Service Company Pvt Ltd", True),
        ("service companies", "Big Service Companies", True),
        ("service companies", "DevServices Platform", False),
        ("service companies", "Customer Service Lead", False),
        ("agencies", "Talent Agency", True),
        ("startups", "an early startup", True),
    ])
    def test_matches(self, term, text, expected):
        from app.ingestion.relevance import _matches_term

        assert _matches_term(term, text) is expected


class TestPayParsingNeverEndsAHunt:
    """A live hunt died on `float('.')` out of "Rs." A bug that reached production once
    becomes a check."""

    @pytest.mark.parametrize("text", [
        "Rs. Competitive salary", "INR .", "₹ .. lakhs", "Rs.", "inr - to -",
        "compensation: ₹28-35 LPA", "Rs 30 LPA", "no pay stated at all",
    ])
    def test_parse_pay_never_raises(self, text):
        lo, hi, label = enrich.parse_pay(text)
        assert lo is None or isinstance(lo, int)

    def test_a_real_range_still_parses(self):
        assert enrich.parse_pay("compensation: Rs 28-35 LPA")[:2] == (2_800_000, 3_500_000)

    def test_a_bare_currency_prefix_is_not_a_number(self):
        assert enrich.parse_pay("Rs. Competitive")[:2] == (None, None)

    def test_one_unreadable_posting_does_not_end_the_store(self, db, user, raw_job, monkeypatch):
        from app.ingestion import enrich as enrich_mod
        from app.db.models import Job
        from app.services import hunt

        calls = {"n": 0}
        real = enrich_mod.enrich

        def flaky(job):
            calls["n"] += 1
            if calls["n"] == 1:
                raise ValueError("boom")
            return real(job)

        monkeypatch.setattr(hunt.enrich, "enrich", flaky)
        rows = [raw_job(source_url="https://x/1", title="A"),
                raw_job(source_url="https://x/2", title="B")]
        kept, filtered, _ = hunt._store(db, user, rows, {"families": [], "exclude": []}, "")
        assert db.query(Job).count() == 1, "the second posting must still be stored"


class TestRoleFamilyTrustsTheTitleFirst:
    """A first cut fell back to the job ad when the title was unclear, and every tech
    company's ad says "engineer" somewhere. A copywriter, a Deal Desk Analyst and a
    Business Development Representative all reached a queue asked for as product plus
    software. Seen once on 3,491 real postings, so it is a check now.

    v1.2 reads the ad again, but only when the title says nothing at all, only in the
    opening and the sentences that introduce the role, and only when exactly one family
    is named there. Every case below still holds."""

    TECH_AD = (
        "About us: we are a fast growing engineering-led company. Our developers ship "
        "software daily. You will work with engineers and product managers across the "
        "backend platform."
    )

    @pytest.mark.parametrize("title,expected", [
        # Was "marketing" until content became a family of its own. The point of this test is
        # that a non-technical title never reads as software, and content is still not software.
        ("copywriter - kuvera", "content"),
        ("Business Development Representative", "sales"),
        ("Deal Desk Analyst", "sales"),
        ("Talent Researcher (Tech)", "people"),
        ("HR Business Partner & People Ops", "people"),
        ("Marketing Operations Manager", "marketing"),
        ("Assistant Manager Finance", "finance"),
        ("Associate PMM", "marketing"),
        ("Senior Manager, Growth Marketing (Performance)", "marketing"),
    ])
    def test_a_non_technical_title_never_reads_as_software(self, title, expected):
        assert role_family.classify(title, self.TECH_AD) == expected

    @pytest.mark.parametrize("title", [
        "Software Engineer, Backend", "Staff Software Developer", "Engineering Manager, Services",
        "SDE II", "Member of Technical Staff", "Senior Frontend Engineer",
    ])
    def test_a_real_engineering_title_still_reads_as_software(self, title):
        assert role_family.classify(title) == "software"

    def test_product_marketing_is_marketing_not_product(self):
        assert role_family.classify("Product Marketing Manager") == "marketing"

    def test_sales_engineer_is_sales_not_software(self):
        assert role_family.classify("Sales Engineer") == "sales"

    def test_an_unreadable_title_returns_none_rather_than_guessing(self):
        assert role_family.classify("Future Territory Managers - Midwest") is None
        assert role_family.classify("", self.TECH_AD) is None

    def test_the_rejection_names_the_family_it_read(self, raw_job):
        criteria = {"families": ["product", "software"], "exclude": [], "cities": [], "prefer": []}
        v = relevance.check(raw_job(title="Business Development Representative"), criteria)
        assert not v.keep
        assert v.reason == "sales role, and your chip asks for product + software"

    def test_an_unreadable_title_still_gets_an_actionable_reason(self, raw_job):
        criteria = {"families": ["product", "software"], "exclude": [], "cities": [], "prefer": []}
        v = relevance.check(raw_job(title="Future Territory Managers"), criteria)
        # The ad is read as a fallback now, so the reason says both were tried.
        assert not v.keep and "what kind of role" in v.reason
        assert "the ad" in v.reason
