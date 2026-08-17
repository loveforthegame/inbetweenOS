"""One test per defect the review swarm confirmed.

Every bug that happens twice becomes an automated check. These happened once, and each
one reached a real user-visible surface, so they are checks now.
"""
from __future__ import annotations

import pytest

from app.connectors.base import RawJob
from app.ingestion import dedupe
from app.services import preferences, verify, ways_in


class TestAnInventedMultiplierNeverPasses:
    """The gate used to fall back to the digits alone when the whole claim was missing,
    so "4x growth" was accepted because an unrelated chunk said "4 pods"."""

    CHUNKS = [
        {"id": 3, "title": "UPI autopay, 40k merchants",
         "body": "Shipped UPI mandate flows; verified metric: 40k merchants live.", "tech": "payments"},
        {"id": 7, "title": "Checkout PO rotation, 4 pods",
         "body": "Acting product owner for checkout across 4 pods.", "tech": "product"},
    ]

    def test_a_multiplier_with_no_source_is_rejected(self):
        check = verify.verify_bullet("Drove 4x growth in UPI mandate approvals for merchants", self.CHUNKS)
        assert check.ok is False
        assert "4x" in (check.reason or "")

    def test_a_percentage_borrowed_from_an_unrelated_number_is_rejected(self):
        check = verify.verify_bullet("Lifted checkout conversion 4%", self.CHUNKS)
        assert check.ok is False

    def test_the_true_claim_still_passes_with_its_magnitude_intact(self):
        check = verify.verify_bullet(
            "Shipped UPI mandate flows used by 40k merchants, cutting drop-off at approval", self.CHUNKS
        )
        assert check.ok is True

    def test_the_magnitude_suffix_is_part_of_the_number(self):
        assert "40k merchants" in [c.lower() for c in verify.extract_claims("used by 40k merchants")]


class TestTheDomainStripIsAPrefixNotACharacterSet:
    """lstrip("www.") ate any leading run of w and dot, so wipro.com became ipro.com and
    rung 2 offered careers@ipro.com as a lead."""

    @pytest.mark.parametrize("url,expected", [
        ("https://www.wipro.com/careers/1", "wipro.com"),
        ("https://wipro.com/careers/1", "wipro.com"),
        ("https://www.wework.com/jobs/1", "wework.com"),
        ("https://workindia.in/jobs/1", "workindia.in"),
        ("https://careers.razorpay.com/jobs/1", "razorpay.com"),
    ])
    def test_real_domains_survive(self, url, expected):
        assert ways_in._domain(url) == expected

    @pytest.mark.parametrize("url", [
        "https://www.workable.com/j/abc",
        "https://jobs.workable.com/j/abc",
        "https://boards.greenhouse.io/x/jobs/1",
        "https://jobs.lever.co/x/1",
    ])
    def test_an_ats_host_is_never_promoted_to_a_company_domain(self, url):
        assert ways_in._domain(url) is None


class TestAlertsWithNoCompanyDoNotCollapse:
    """Five links under one Gmail subject share a title, a placeholder company and an
    empty location, so they hashed to one key and four real jobs vanished into a
    duplicate count with no row and no reason."""

    def _alert(self, n):
        return RawJob(
            source="gmail", source_logo="gmail", external_id=f"m1#{n}",
            title="Product Manager jobs for you", company_name="from your alerts",
            source_url=f"https://www.linkedin.com/jobs/view/{n}",
        )

    def test_five_links_in_one_email_stay_five_jobs(self):
        kept, dupes = dedupe.collapse([self._alert(i) for i in range(5)])
        assert len(kept) == 5 and dupes == 0

    def test_the_same_link_twice_is_still_one(self):
        kept, dupes = dedupe.collapse([self._alert(1), self._alert(1)])
        assert len(kept) == 1 and dupes == 1

    def test_a_named_company_still_dedupes_by_role(self):
        rows = [
            RawJob(source="naukri", external_id="1", title="Sr. Software Engineer II",
                   company_name="Razorpay Pvt Ltd", location="Bangalore", source_url="https://a/1"),
            RawJob(source="greenhouse", external_id="2", title="Senior Software Engineer 2",
                   company_name="Razorpay", location="Bengaluru", source_url="https://b/2"),
        ]
        kept, dupes = dedupe.collapse(rows)
        assert len(kept) == 1 and dupes == 1


class TestThePayChipAgreesWithThePayFilter:
    """rstrip('.0') took a character SET, so a 20L floor was labelled 2L."""

    @pytest.mark.parametrize("sentence,label,floor", [
        ("product roles, 20L+", "₹20L+", 2_000_000),
        ("product roles, 25L+", "₹25L+", 2_500_000),
        ("product roles, 30L", "₹30L+", 3_000_000),
        ("product roles, 1.5Cr", "₹1.5Cr+", 15_000_000),
        ("product roles, 80k", "₹80k+", 80_000),
    ])
    def test_label_matches_floor(self, sentence, label, floor):
        chip = next(c for c in preferences.compile_sentence(sentence) if c["kind"] == "pay")
        assert chip["label"] == label
        assert chip["value"]["min"] == floor


class TestTheSourcesCardShowsRealCounts:
    def test_a_source_reports_what_the_door_kept(self, db, user, raw_job, monkeypatch):
        from app.services import hunt

        rows = [
            raw_job(title="Product Manager", location="Bengaluru", source_url="https://x/1"),
            raw_job(title="Senior Backend Engineer", location="Bengaluru", source_url="https://x/2"),
        ]
        for r in rows:
            r.raw["source_group"] = "ats"
        criteria = {"families": ["product"], "exclude": [], "cities": [], "prefer": []}
        kept, filtered, per_group = hunt._store(db, user, rows, criteria, "")
        assert per_group["ats"] == {"kept": 1, "filtered": 1}
        assert (kept, filtered) == (1, 1)


class TestChangingChipsReAppliesTheDoor:
    """Adding "no consulting" left every consulting job already in the queue sitting
    there, which reads as the chip being ignored."""

    def _job(self, db, user, title, company, key):
        from app.db.models import Job

        job = Job(user_id=user, title=title, company_name=company, source="greenhouse",
                  source_url=f"https://x/{key}", dedupe_key=key, location="Bengaluru, India")
        db.add(job)
        db.flush()
        return job

    def test_a_new_exclude_chip_hides_jobs_already_stored(self, db, user):
        from app.services import scoring_svc

        self._job(db, user, "Product Manager", "Acme Consulting", "r1")
        keep = self._job(db, user, "Product Manager", "Razorpay", "r2")
        preferences.replace_all(db, user, [
            {"kind": "role", "label": "product", "value": {"families": ["product"]}},
            {"kind": "exclude", "label": "consulting", "value": {"term": "consulting"}},
        ])
        scoring_svc.redoor(db, user)
        from app.services import jobs as jobs_svc

        today = jobs_svc.today(db, user)
        assert [r["id"] for r in today["queue"]] == [keep.id]
        assert today["filtered"][0]["reason"] == "your chip: no consulting"

    def test_removing_a_chip_restores_what_it_had_hidden(self, db, user):
        from app.services import jobs as jobs_svc, scoring_svc

        self._job(db, user, "Product Manager", "Acme Consulting", "r3")
        preferences.replace_all(db, user, [
            {"kind": "exclude", "label": "consulting", "value": {"term": "consulting"}},
        ])
        scoring_svc.redoor(db, user)
        assert jobs_svc.today(db, user)["counts"]["queue"] == 0
        preferences.replace_all(db, user, [])
        scoring_svc.redoor(db, user)
        assert jobs_svc.today(db, user)["counts"]["queue"] == 1

    def test_a_job_the_user_unhid_stays_visible(self, db, user):
        from app.services import jobs as jobs_svc, scoring_svc

        job = self._job(db, user, "Product Manager", "Acme Consulting", "r4")
        job.filtered_out = True
        job.filtered_reason = "your chip: no consulting"
        db.flush()
        jobs_svc.unhide(db, user, job.id)
        preferences.replace_all(db, user, [
            {"kind": "exclude", "label": "consulting", "value": {"term": "consulting"}},
        ])
        scoring_svc.redoor(db, user)
        assert jobs_svc.today(db, user)["counts"]["queue"] == 1


class TestNothingIsWrittenBeforeTheClick:
    """A card matched by a substring of a pasted email had its reply timestamp written
    immediately, which closed the bump window on a role the email might not be about."""

    def test_classifying_writes_nothing(self, client):
        cid = client.post("/api/applications", json={
            "title": "PM, Payments", "company_name": "Razorpay"
        }).json()["card"]["id"]
        before = client.get("/api/tracker").json()
        client.post("/api/tracker/classify", json={
            "text": "Hi, we would love to schedule an interview at Razorpay."})
        after = client.get("/api/tracker").json()
        assert before == after, "classify must leave the board exactly as it found it"

    def test_accepting_moves_the_card_and_starts_the_reply_clock(self, client):
        client.post("/api/applications", json={"title": "PM, Payments", "company_name": "Razorpay"})
        p = client.post("/api/tracker/classify", json={
            "text": "Hi, we would love to schedule an interview at Razorpay."}).json()["proposal"]
        r = client.post("/api/tracker/accept", json={
            "application_id": p["application_id"], "status": p["to_status"],
            "version": p["version"], "reply": p["reply"]})
        assert r.status_code == 200, r.text
        card = r.json()["card"]
        assert card["status"] == "interview"
        assert card["replied"] is True


class TestPurgeEverythingLeavesNothing:
    def test_the_audit_log_goes_too(self, client):
        client.patch("/api/profile", json={"name": "Abhinav", "email": "abhinav@example.com"})
        client.post("/api/profile/chunks", json={"text": "A fact about my work"})
        assert client.get("/api/settings").json()["storage"]["audit_rows"] > 0
        client.post("/api/settings/purge?scope=everything")
        # The export is the only way to see what is left, and it must show nothing.
        left = client.get("/api/settings/export").json()
        assert left["chunks"] == [] and left["profile"] == []
        # The purge itself is the only row that may remain.
        assert len(left["audit_log"]) <= 1


class TestASingleFilterCanBeAddedWithoutLosingTheRest:
    def test_adding_one_chip_keeps_the_others(self, client):
        chips = client.post("/api/chips/compile", json={
            "sentence": "product roles in Bangalore, 25L+"}).json()["chips"]
        client.put("/api/chips", json={"sentence": "x", "chips": chips})
        before = len(client.get("/api/chips").json()["chips"])
        r = client.post("/api/chips", json={
            "kind": "exclude", "label": "consulting", "value": {"term": "consulting"}})
        assert r.status_code == 201
        after = client.get("/api/chips").json()["chips"]
        assert len(after) == before + 1
        assert any(c["label"] == "consulting" for c in after)


class TestTheOpenerRouteAnswersWithASentence:
    def test_a_dash_rung_is_a_422_not_a_500(self, client, db):
        from app.config import get_settings
        from app.db.models import Job

        real = get_settings().user_id
        db.add(Job(user_id=real, title="PM", company_name="BigCo", source="greenhouse",
                   source_url="https://boards.greenhouse.io/x/1", dedupe_key="o1", is_startup=False))
        db.commit()
        job_id = client.get("/api/today").json()["queue"][0]["id"]
        r = client.post(f"/api/jobs/{job_id}/opener", json={"rung": 5})
        assert r.status_code == 422
        assert "dash" in r.json()["detail"]


class TestTheFirstQueueHeadlineFires:
    def test_the_first_completed_hunt_says_first_queue_done(self, db, user):
        from app.db.models import Job, PipelineRun
        from app.services import jobs as jobs_svc

        db.add(PipelineRun(user_id=user, kind="hunt", fetched=14, kept=4, filtered=5, ok=True))
        db.add(Job(user_id=user, title="PM", company_name="Razorpay", source="greenhouse",
                   source_url="https://x/1", dedupe_key="d1"))
        db.flush()
        assert jobs_svc.today(db, user)["digest"]["headline"] == "First queue done."

    def test_the_second_hunt_says_good_morning(self, db, user):
        from app.db.models import PipelineRun
        from app.services import jobs as jobs_svc, profile as profile_svc

        profile_svc.update(db, user, {"name": "Abhinav"})
        for _ in range(2):
            db.add(PipelineRun(user_id=user, kind="hunt", fetched=14, ok=True))
        db.flush()
        assert jobs_svc.today(db, user)["digest"]["headline"] == "Morning, Abhinav."


class TestTheGateComparesValuesNotSpelling:
    """A model writes "40,000 merchants" from a chunk that says "40k merchants". Those
    are the same fact, and rejecting one for the other is a false accusation."""

    CHUNKS = [{"id": 2, "title": "UPI autopay for 40k merchants",
               "body": "Shipped UPI mandate flows; verified metric: 40k merchants live.",
               "tech": "payments"}]

    @pytest.mark.parametrize("bullet", [
        "Shipped UPI mandate flows used by 40k merchants",
        "Shipped UPI autopay flows to 40,000 live merchants",
        "Shipped UPI autopay flows to 40000 merchants",
    ])
    def test_the_same_number_passes_however_it_is_written(self, bullet):
        assert verify.verify_bullet(bullet, self.CHUNKS).ok is True

    @pytest.mark.parametrize("bullet", [
        "Shipped UPI flows to 400,000 merchants",
        "Shipped UPI flows to 4k merchants",
    ])
    def test_a_different_number_is_still_refused(self, bullet):
        assert verify.verify_bullet(bullet, self.CHUNKS).ok is False

    def test_a_unit_that_changes_meaning_must_still_match(self):
        assert verify.verify_bullet("Grew merchants 40x", self.CHUNKS).ok is False


class TestBulletsArriveInEitherShape:
    """The prompt asks for a list of strings; models routinely answer with a list of
    objects. Stringifying those put a Python dict repr on a resume."""

    def test_objects_are_unwrapped(self):
        from app.ai.generate_cv import _texts

        assert _texts([{"text": "Shipped a thing"}, "Did another thing",
                       {"bullet": "Third"}, {"line": "Fourth"}]) == [
            "Shipped a thing", "Did another thing", "Third", "Fourth"]

    def test_empty_and_junk_entries_are_dropped(self):
        from app.ai.generate_cv import _texts

        assert _texts([{"text": "  "}, "", None, {"evidence": ["KB #1"]}]) == []


class TestGeneratedTextSurvivesAnyJsonShape:
    """Models answer the same prompt with {"text":...}, {"body":...} or a bare string.
    Returning "" from the shapes we did not anticipate produced an empty opener with a
    Copy button next to it."""

    @pytest.mark.parametrize("payload,expected", [
        ({"text": "Hi Priya, saw the opening."}, "Hi Priya, saw the opening."),
        ({"body": "Hi Priya, saw the opening."}, "Hi Priya, saw the opening."),
        ({"subject": "Role", "body": "Hi Priya."}, "Hi Priya."),
        ({"message": "Hi Priya."}, "Hi Priya."),
        ("Hi Priya.", "Hi Priya."),
        ([{"text": "Hi Priya."}], "Hi Priya."),
    ])
    def test_the_words_are_found(self, payload, expected):
        from app.ai.opener import _first_text

        assert _first_text(payload) == expected

    def test_an_empty_payload_is_an_error_not_an_empty_draft(self, monkeypatch):
        from app.ai import client, opener as ai_opener

        monkeypatch.setattr(client, "complete_json", lambda *a, **k: ({"used_chunks": []}, "m"))
        monkeypatch.setattr(ai_opener.client, "complete_json", lambda *a, **k: ({"used_chunks": []}, "m"))
        with pytest.raises(client.LLMUnavailable):
            ai_opener.draft(job_title="PM", company="Razorpay", description="",
                            chunks=[{"id": 1, "title": "x", "body": "y"}], to_who="Priya")


class TestTheReadBackNeverContradictsItself:
    """readback_ok False beside "every line came back intact" is a red flag the user
    cannot act on."""

    def test_a_verdict_with_no_finding_does_not_fail_the_file(self, db, user, monkeypatch, tmp_path):
        from app.ai import generate_cv as ai_cv
        from app.db.models import Job, Resume
        from app.services import generation, profile as profile_svc

        profile_svc.update(db, user, {"name": "Abhinav", "email": "a@example.com"})
        job = Job(user_id=user, title="PM", company_name="Razorpay", source="greenhouse",
                  source_url="https://x/1", dedupe_key="pdf1")
        db.add(job)
        db.flush()
        row = Resume(user_id=user, job_id=job.id,
                     bullets=[{"text": "Rebuilt billing as Go services", "traces_to": "KB #1"}])
        db.add(row)
        db.flush()

        monkeypatch.setattr(ai_cv, "readback",
                            lambda **kw: {"ok": False, "note": "", "problems": [], "model": "m"})
        result = generation.build_pdf(db, user, row.id)
        assert result["missing"] == []
        assert result["readback_ok"] is True, "a verdict with nothing to point at must not fail the file"

    def test_a_verdict_with_a_finding_does_fail_the_file(self, db, user, monkeypatch):
        from app.ai import generate_cv as ai_cv
        from app.db.models import Job, Resume
        from app.services import generation, profile as profile_svc

        profile_svc.update(db, user, {"name": "Abhinav"})
        job = Job(user_id=user, title="PM", company_name="Razorpay", source="greenhouse",
                  source_url="https://x/2", dedupe_key="pdf2")
        db.add(job)
        db.flush()
        row = Resume(user_id=user, job_id=job.id,
                     bullets=[{"text": "Rebuilt billing as Go services", "traces_to": "KB #1"}])
        db.add(row)
        db.flush()

        monkeypatch.setattr(ai_cv, "readback", lambda **kw: {
            "ok": False, "note": "The dates column is scrambled.", "problems": [], "model": "m"})
        result = generation.build_pdf(db, user, row.id)
        assert result["readback_ok"] is False
        assert "scrambled" in result["readback_note"]
