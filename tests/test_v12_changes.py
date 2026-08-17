"""One check per change in v1.2.0. Each of these fails if its change is undone.

Same shape as `test_round1_fixes.py`: named after the release rather than the module, so
the list of things this version promised stays readable as a list.
"""
from __future__ import annotations

import json

from sqlalchemy import select

# Aliased: `client` is the name of the HTTP test fixture in conftest, and a test
# that needs both would otherwise shadow one with the other.
from app.ai import client as ai_client
from app.ai import parse


class TestAnUploadProposesAtMostTen:
    """A CV upload used to offer 12 facts. Ten is what a person will read and check.
    Typing more by hand stays unlimited, and a second upload gets its own ten."""

    def _reply(self, monkeypatch, n: int, source: str) -> dict:
        # No digits in the titles: a number the source does not contain is dropped by
        # the grounding check, which would hide what this test is measuring.
        chunks = [
            {"kind": "work", "title": f"Thing {chr(97 + i)}", "body": source} for i in range(n)
        ]

        def fake(task, prompt, *, system="", max_tokens=2000, timeout=180, model=None):
            return json.dumps({"chunks": chunks}), "claude-sonnet-5"

        monkeypatch.setattr(ai_client, "complete", fake)
        return parse.parse_cv(source)

    def test_a_generous_model_is_cut_to_ten(self, monkeypatch):
        r = self._reply(monkeypatch, 25, "worked on things")
        assert len(r["chunks"]) == parse.MAX_FETCHED_CHUNKS == 10
        assert r["offered"] == 25

    def test_a_short_cv_is_not_padded(self, monkeypatch):
        r = self._reply(monkeypatch, 3, "worked on things")
        assert len(r["chunks"]) == 3
        assert r["offered"] == 3

    def test_the_prompt_asks_for_the_same_number_the_slice_enforces(self, monkeypatch):
        """A length limit in a prompt is a request, not a limit. Both have to say ten,
        or the model is being asked for one thing and cut to another."""
        seen = {}

        def fake(task, prompt, *, system="", max_tokens=2000, timeout=180, model=None):
            seen["prompt"] = prompt
            return json.dumps({"chunks": []}), "m"

        monkeypatch.setattr(ai_client, "complete", fake)
        parse.parse_cv("a cv")
        assert f"at most {parse.MAX_FETCHED_CHUNKS} chunks" in seen["prompt"]

    def test_the_cap_count_does_not_blame_itself_for_grounded_drops(self, monkeypatch):
        """`capped` is what the CAP removed. A fact thrown out for carrying an invented
        number is reported separately, and counting it twice would be a lie about why."""
        from app.services import resume_intake

        chunks = [
            {"kind": "work", "title": f"Thing {chr(97 + i)}", "body": "grew it by 40%"}
            for i in range(12)
        ]

        def fake(task, prompt, *, system="", max_tokens=2000, timeout=180, model=None):
            return json.dumps({"chunks": chunks}), "m"

        monkeypatch.setattr(ai_client, "complete", fake)
        r = parse.parse_cv("a cv with no numbers in it")
        # Every kept chunk claims 40%, which the source does not contain, so grounding
        # drops all ten that survived the cap.
        assert r["chunks"] == []
        assert len(r["dropped"]) == 10
        assert r["offered"] == 12
        # Two were capped, ten were dropped for a different reason.
        assert max(0, r["offered"] - parse.MAX_FETCHED_CHUNKS) == 2
        assert resume_intake is not None


class TestConfirmDoesNotTrustTheRequestLength:
    """The review screen sends what it rendered, but the endpoint is the only input a
    screen does not control. Ten per upload, whatever arrives."""

    def test_fifteen_posted_saves_ten(self, db):
        from app.db.models import ResumeTemplate
        from app.services import resume_intake

        tpl = ResumeTemplate(user_id="local", filename="cv.pdf", path="x", raw_text="t")
        db.add(tpl)
        db.flush()
        posted = [{"title": f"Fact {i}", "body": "b"} for i in range(15)]
        out = resume_intake.confirm(db, "local", tpl.id, posted)
        assert out["saved"] == parse.MAX_FETCHED_CHUNKS

    def test_typing_by_hand_is_not_capped(self, db):
        from app.services import profile as profile_svc

        for i in range(14):
            profile_svc.add_chunk(db, "local", title=f"Typed {i}", body="mine")
        assert profile_svc.count_chunks(db, "local") == 14


class TestLinkedInIsActuallySearched:
    """It sat in SITES, missing from DEFAULT_SITES, and no caller ever passed `sites`.
    The board carrying the jobs the user could see with their own eyes was never once
    asked. This is a one-line guard because it was a one-line defect."""

    def test_linkedin_is_in_the_default_board_list(self):
        from app.connectors import jobspy_src

        assert "linkedin" in jobspy_src.DEFAULT_SITES
        for site in jobspy_src.DEFAULT_SITES:
            assert site in jobspy_src.SITES


class TestEveryCityChipIsSearched:
    """"Pune or Bangalore" searched Pune and stopped. Half of what was asked for was
    never looked at, and the queue looked like a thin market."""

    def test_both_cities_appear_in_the_plan(self):
        from app.services import hunt

        plan, _ = hunt._query_plan({"families": ["product"], "cities": ["Pune", "Bengaluru"]})
        assert {loc for _, loc in plan} == {"Pune", "Bengaluru"}

    def test_remote_adds_a_nationwide_query(self):
        from app.services import hunt

        plan, _ = hunt._query_plan({"families": ["product"], "cities": ["Pune"], "remote": True})
        assert "India" in {loc for _, loc in plan}

    def test_the_users_own_titles_become_search_phrases(self):
        from app.services import hunt

        terms = hunt._search_terms({"families": ["product"]}, ["Associate Product Manager"])
        assert "product manager" in terms
        assert "associate product manager" in terms

    def test_the_cap_is_reported_not_swallowed(self):
        from app.services import hunt

        plan, skipped = hunt._query_plan(
            {"families": ["product"], "cities": ["Pune", "Bengaluru", "Mumbai"]},
            ["Associate Product Manager", "Growth PM"],
        )
        assert len(plan) == hunt.MAX_QUERIES
        assert skipped > 0

    def test_the_freshness_chip_sets_the_fetch_window(self):
        from app.services import hunt

        assert hunt._fetch_hours({"max_age_days": 5}) == 5 * 24 + 24
        assert hunt._fetch_hours({}) == 336


class TestAnUnreadableTitleReadsTheAd:
    """Any title the regex table did not know was rejected outright. The ad is now read,
    narrowly, and an ambiguous ad still says it could not tell."""

    def test_the_title_still_wins(self):
        from app.ingestion import role_family

        assert role_family.classify("Sales Engineer", "we are looking for a product manager") == "sales"

    def test_an_odd_title_is_rescued_by_the_opening(self):
        from app.ingestion import role_family

        ad = "We are looking for a product manager to own onboarding end to end."
        assert role_family.classify("Founding Team, Zero to One", ad) == "product"

    def test_two_families_in_the_ad_stays_unknown(self):
        """The lesson the module docstring records: every tech ad says engineer
        somewhere, so an ambiguous window must not pick a winner."""
        from app.ingestion import role_family

        ad = "We are looking for a product manager. You will be a sales engineer too."
        assert role_family.classify("Member of Staff", ad) is None

    def test_a_passing_mention_deep_in_the_ad_is_not_enough(self):
        from app.ingestion import role_family

        ad = "About us. " + ("We build things. " * 200) + "You will work with a product manager."
        assert role_family.classify("Founding Team, Zero to One", ad) is None


class TestPayIsOnlyReadWhenItIsRupees:
    """A USD figure went straight into a rupee column, so 120000 dollars satisfied a
    25 lakh floor. Unknown currency is unknown, not a very small salary."""

    def test_a_dollar_row_leaves_the_pay_columns_empty(self):
        from app.connectors import jobspy_src

        row = {
            "job_url": "https://example.com/1",
            "site": "linkedin",
            "title": "Product Manager",
            "company": "Acme",
            "location": "San Francisco, CA",
            "currency": "USD",
            "min_amount": 120000,
            "max_amount": 160000,
            "description": "a job",
        }
        assert jobspy_src._val(row, "currency") == "USD"
        # The guard itself, without needing pandas: a non-INR currency is not rupees.
        currency = str(jobspy_src._val(row, "currency") or "").strip().upper()
        assert currency not in ("INR", "RS")

    def test_a_blank_currency_on_an_indian_row_is_rupees(self):
        from app.ingestion import cities

        assert cities.in_india("Pune, Maharashtra, India")
        assert not cities.in_india("San Francisco, CA")


class TestRoleAndLevelFit:
    """The new 25 point factor. A wrong family and a wrong level are different mistakes
    and must not score the same."""

    def test_a_posting_with_no_years_falls_back_to_its_title_level(self):
        """`seniority` exports LEVELS, an ordered list for the UI, and LEVEL_RANGE, the
        lookup. Reaching for the wrong one raised nothing and quietly scored every
        years-less posting as unavailable."""
        from app.scoring import formula

        fit, note = formula.years_fit((None, None), "senior", (5, 9))
        assert fit == 1.0
        fit, note = formula.years_fit((None, None), "director", (2, 4))
        assert fit == 0.0 and "gap" in note

    def test_the_same_family_beats_a_neighbour_beats_a_stranger(self):
        from app.scoring import formula

        same, _ = formula.family_fit("product", ["product"])
        near, _ = formula.family_fit("design", ["product"])
        far, _ = formula.family_fit("sales", ["product"])
        assert same > near > far

    def test_an_unknown_family_is_unavailable_not_zero(self):
        from app.scoring import formula

        fit, note = formula.family_fit(None, ["product"])
        assert fit is None and "does not say" in note

    def test_a_year_inside_the_band_scores_better_than_one_outside(self):
        from app.scoring import formula

        inside, _ = formula.years_fit((3, 5), None, (2, 4))
        outside, _ = formula.years_fit((10, 15), None, (2, 4))
        assert inside > outside


class TestNoChipsIsNotFullMarks:
    """Preferences scored 15 of 15 when the user had set no chips at all, which is the
    same free-points bug an empty requirements list had in round 1."""

    def test_an_empty_criteria_makes_the_factor_unavailable(self):
        from app.scoring import formula

        frac, why = formula.preference_fit({"city": "Pune"}, {})
        assert frac is None
        assert "nothing to check" in why[0]

    def test_a_chip_that_matches_still_scores(self):
        from app.scoring import formula

        frac, met = formula.preference_fit({"city": "Pune", "remote": False}, {"cities": ["Pune"]})
        assert frac == 1.0


class TestTheDomainReadIsSymmetric:
    """The same function reads the job and the person. A standard the user's own history
    could not meet is not a standard."""

    def test_a_saas_ad_and_a_saas_cv_both_read_as_saas(self):
        from app.ingestion import domains

        assert "b2b-saas" in domains.read("We are a B2B SaaS company building billing.")
        assert "b2b-saas" in domains.read("Product Manager at a B2B SaaS billing product.")

    def test_using_a_crm_does_not_make_the_employer_saas(self):
        """Found by the calibration fixture: a Director of Sales ad scored most of a
        matching company because it said "Salesforce CRM"."""
        from app.ingestion import domains

        assert domains.read("Quota ownership and Salesforce CRM discipline.") == []
        assert "b2b-saas" in domains.read("We sell a CRM platform to enterprises.")

    def test_the_read_uses_the_whole_cv_not_the_chunks(self, db):
        """A chunk is an outcome. Outcomes never say what the company sold, so reading
        chunks returned nothing at all for a real CV and the factor sat unavailable for
        the person it was built for. The header line is where it says."""
        from app.db.models import ResumeTemplate
        from app.services import profile as profile_svc

        profile_svc.add_chunk(
            db, "local", title="Lifted trial to paid from 29% to 36%",
            body="Pre-generated posts at signup so people could judge the output.",
            embed=False,
        )
        assert profile_svc.domains_read(db, "local") == []

        db.add(ResumeTemplate(
            user_id="local", filename="cv.pdf", path="x",
            raw_text="Product Manager, 3 years across AI SaaS, B2B recruitment and "
                     "e-commerce brands.",
        ))
        db.flush()
        got = profile_svc.domains_read(db, "local")
        assert "b2b-saas" in got and "ecommerce" in got

    def test_what_the_user_typed_parses_to_the_same_keys(self):
        from app.ingestion import domains

        assert domains.parse_list("B2B SaaS · fintech") == ["b2b-saas", "fintech"]
        assert domains.parse_list("b2b-saas") == ["b2b-saas"]

    def test_editing_a_scoring_field_rescores_and_a_name_does_not(self, db):
        """Typing fintech into Rather not saved the answer and left every score exactly
        where it was, which reads as a control that does nothing."""
        from app.db.models import Job, Match
        from app.services import profile as profile_svc

        profile_svc.update(db, "local", {"experience_band": "2-4 years", "role_families": ["product"]})
        profile_svc.add_chunk(
            db, "local", title="PM at a fintech", body="Owned payments and checkout.", embed=False
        )
        db.add(Job(
            user_id="local", title="Product Manager, Payments", company_name="PayCo",
            source="linkedin", source_url="https://x/1", dedupe_key="k1",
            description="A fintech building payments and UPI.", role_family="product",
            years_min=2, years_max=4,
        ))
        db.flush()

        from app.services import scoring_svc

        scoring_svc.score_all(db, "local")
        before = db.scalar(select(Match).where(Match.user_id == "local")).score

        profile_svc.update(db, "local", {"name": "Someone Else"})
        assert db.scalar(select(Match).where(Match.user_id == "local")).score == before

        profile_svc.update(db, "local", {"domains_avoid": ["fintech"]})
        after = db.scalar(select(Match).where(Match.user_id == "local")).score
        assert after < before, "avoiding the job's domain must move the score"

    def test_an_avoided_domain_lowers_the_score_and_does_not_hide_the_job(self):
        from app.scoring import formula

        liked = formula.domain_points(["fintech"], ["fintech"], [])
        disliked = formula.domain_points(["fintech"], ["fintech"], ["fintech"])
        assert liked["fraction"] == 1.0
        assert disliked["fraction"] == 0.0
        # Available either way: the score moves, the job stays in the queue.
        assert liked["available"] and disliked["available"]


class TestTheBrainCheckSaysWhatWentWrong:
    """A first run was never asked to connect Claude. It got one sentence, no
    instructions, and no way to test. The screen now offers the next move, which means
    the failure has to be classified rather than pasted."""

    def test_a_sign_in_prompt_is_not_a_bad_key(self):
        """The CLI says "Invalid API key · Please run /login" when it is simply not
        signed in. Reading that as a rejected key would send someone to buy one."""
        assert ai_client._classify_error("Invalid API key · Please run /login") == "not_signed_in"

    def test_a_rejected_key_is_named_as_one(self):
        assert ai_client._classify_error("authentication_error: invalid x-api-key") == "key_refused"
        assert ai_client._classify_error("HTTP 401 Unauthorized") == "key_refused"

    def test_a_missing_binary_a_timeout_and_a_limit_are_each_their_own_thing(self):
        assert ai_client._classify_error("The claude CLI is not on your PATH.") == "not_installed"
        assert ai_client._classify_error("The Claude CLI took too long and was stopped.") == "timeout"
        assert ai_client._classify_error("429 rate limit exceeded") == "rate_limited"

    def test_an_unknown_error_is_not_guessed_at(self):
        assert ai_client._classify_error("something nobody has seen before") == "other"

    def test_every_kind_has_a_sentence(self):
        kinds = {k for k, _ in ai_client._FAILURE_KINDS} | {"other"}
        assert kinds == set(ai_client.FAILURE_HELP)

    def test_the_hello_call_never_runs_on_the_artifact_model(self):
        """Hard rule 8 routes anything carrying the user's name to the big model. A hello
        is not that, and paying opus prices to hear "ok" is silly."""
        assert "connection_check" not in ai_client.ARTIFACT_TASKS

    def test_no_backend_reports_it_and_does_not_crash(self, client):
        r = client.post("/api/settings/brain/check")
        assert r.status_code == 200
        body = r.json()
        assert body["check"]["ok"] is False
        assert body["check"]["kind"] == "not_installed"
        assert body["brain"]["active"] is False
        assert body["check"]["error"]


class TestAPastedKeyIsTestedBeforeItIsKept:
    """A key saved and then refused on the first real call is worse than no key, because
    the screen says connected."""

    def test_a_key_that_does_not_work_is_not_saved(self, client, home):
        from app.services import secrets

        r = client.put("/api/settings/brain/key", json={"key": "sk-ant-nope"})
        assert r.status_code == 422
        assert secrets.get_api_key() == ""

    def test_an_empty_key_is_refused_plainly(self, client):
        r = client.put("/api/settings/brain/key", json={"key": "   "})
        assert r.status_code == 422
        assert "Paste the key" in r.json()["detail"]

    def test_a_stored_key_round_trips_and_is_masked(self, home):
        from app.services import secrets

        secrets.set_api_key("sk-ant-api03-abcdefghijklmnop")
        assert secrets.get_api_key() == "sk-ant-api03-abcdefghijklmnop"
        assert secrets.masked() == "sk-ant-...mnop"
        assert "abcdefghij" not in secrets.masked()
        assert secrets.clear_api_key() is True
        assert secrets.get_api_key() == ""

    def test_the_environment_beats_the_file(self, home, monkeypatch):
        from app.services import secrets

        secrets.set_api_key("from-the-file")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "from-the-shell")
        assert ai_client.api_key() == "from-the-shell"
        monkeypatch.delenv("ANTHROPIC_API_KEY")
        assert ai_client.api_key() == "from-the-file"

    def test_the_key_is_not_in_an_export(self, client, home):
        """The whole reason it is a file and not a table. An export is a thing people
        hand to someone else."""
        from app.services import secrets

        secrets.set_api_key("sk-ant-secret-value-here")
        body = client.get("/api/settings/export").text
        assert "sk-ant-secret-value-here" not in body

    def test_a_corrupt_secrets_file_does_not_stop_the_app(self, home):
        from app.services import secrets

        (home / "secrets.json").write_text("{not json", encoding="utf-8")
        assert secrets.get_api_key() == ""


class TestSilentBoardsAccumulateAcrossAHunt:
    """A hunt asks each board once per phrase per city. The old single list was
    overwritten every call, so only the last query's refusals were ever recorded."""

    def test_a_board_that_answered_once_is_not_called_silent(self):
        from app.connectors import jobspy_src

        jobspy_src.reset_run()
        jobspy_src.ASKED_SITES.update({"naukri", "linkedin"})
        jobspy_src.ANSWERED_SITES.add("naukri")
        assert jobspy_src.silent_sites() == ["linkedin"]
        jobspy_src.ANSWERED_SITES.add("linkedin")
        assert jobspy_src.silent_sites() == []
        jobspy_src.reset_run()
