"""The API every screen reads. On an empty database each endpoint returns an empty
collection with a shape the screen can render, and nothing is hardcoded.
"""
from __future__ import annotations

import io

import pytest

EMPTY_SHAPES = {
    "/api/today": {"queue": [], "filtered": []},
    "/api/tracker": {"total": 0},
    "/api/chips": {"chips": []},
    "/api/profile/chunks": {"chunks": [], "total": 0},
}


class TestBoots:
    def test_health(self, client):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["ok"] is True

    def test_index_is_served(self, client):
        r = client.get("/")
        assert r.status_code == 200
        assert "inbetween_" in r.text
        assert 'id="scr-today"' in r.text

    def test_every_static_module_the_page_asks_for_exists(self, client):
        assert client.get("/static/js/app.js").status_code == 200
        assert client.get("/static/css/tokens.css").status_code == 200
        assert client.get("/static/css/screens.css").status_code == 200
        assert client.get("/static/css/components.css").status_code == 200

    def test_an_unknown_api_path_is_a_json_404_not_the_page(self, client):
        r = client.get("/api/nope")
        assert r.status_code == 404
        assert r.headers["content-type"].startswith("application/json")


class TestEmptyDatabaseRendersEverything:
    @pytest.mark.parametrize("path", sorted(EMPTY_SHAPES))
    def test_shape(self, client, path):
        r = client.get(path)
        assert r.status_code == 200, r.text
        body = r.json()
        for key, expected in EMPTY_SHAPES[path].items():
            assert body[key] == expected, f"{path}.{key}"

    def test_today_says_nothing_has_been_hunted(self, client):
        body = client.get("/api/today").json()
        assert body["hunted_ever"] is False
        assert body["digest"]["first_run"] is True
        assert body["counts"]["queue"] == 0
        # Every source group has a status before a hunt has run, so the panel never shows a
        # blank row. Five of them since the keyless remote boards were added.
        from app.services.settings_svc import SOURCE_GROUPS

        assert len(body["sources"]) == len(SOURCE_GROUPS) == 5
        assert all(s["status"] == "never" for s in body["sources"])
        # The one group that works on a fresh clone with nothing installed and nothing
        # connected. If this stops defaulting on, a first hunt goes quiet again.
        on_by_default = {s["key"] for s in body["sources"] if s["enabled"]}
        assert "remote_boards" in on_by_default

    def test_settings_reports_the_brain_honestly(self, client):
        body = client.get("/api/settings").json()
        assert body["brain"]["backend"] == "none"
        assert body["brain"]["active"] is False
        assert body["brain"]["help"]

    def test_tracker_rates_are_none_not_zero(self, client):
        for r in client.get("/api/tracker").json()["rates"]:
            assert r["rate"] is None

    def test_a_missing_job_is_a_sentence_not_a_stack_trace(self, client):
        r = client.get("/api/jobs/9999")
        assert r.status_code == 404
        assert "queue" in r.json()["detail"]


class TestProfileRoundTrip:
    def test_patch_then_read(self, client):
        client.patch("/api/profile", json={"name": "Abhinav", "experience_band": "2-5 years"})
        body = client.get("/api/profile").json()
        assert body["name"] == "Abhinav"
        assert body["experience_band"] == "2-5 years"

    def test_add_and_delete_a_chunk(self, client):
        r = client.post("/api/profile/chunks", json={"text": "Built a Go billing service\nRetired the PHP path"})
        assert r.status_code == 201
        cid = r.json()["id"]
        assert client.get("/api/profile/chunks").json()["total"] == 1
        assert client.delete(f"/api/profile/chunks/{cid}").status_code == 200
        assert client.get("/api/profile/chunks").json()["total"] == 0

    def test_an_empty_chunk_is_refused_with_a_sentence(self, client):
        r = client.post("/api/profile/chunks", json={"text": "   "})
        assert r.status_code == 422
        assert "chunk" in r.json()["detail"].lower()

    def test_search_without_the_model_says_so(self, client):
        client.post("/api/profile/chunks", json={"text": "Go services for billing"})
        body = client.get("/api/profile/chunks?q=backend engineer").json()
        if body["available"]:
            pytest.skip("the embedding model is installed on this machine")
        assert body["chunks"] == []
        assert "not installed" in body["note"] or "could not be loaded" in body["note"]


class TestChips:
    def test_compile_then_save(self, client):
        chips = client.post("/api/chips/compile", json={
            "sentence": "find product and dev roles in Bangalore, 25L+, no service companies, startups preferred"
        }).json()["chips"]
        kinds = {c["kind"] for c in chips}
        assert {"role", "where", "pay", "exclude", "prefer"} <= kinds
        client.put("/api/chips", json={"sentence": "x", "chips": chips})
        assert len(client.get("/api/chips").json()["chips"]) == len(chips)

    def test_compiling_does_not_save(self, client):
        client.post("/api/chips/compile", json={"sentence": "product roles in Pune"})
        assert client.get("/api/chips").json()["chips"] == []


class TestUploads:
    def test_a_text_cv_is_read_and_its_layout_learned(self, client):
        cv = (
            "Abhinav\nabhinav@example.com\n\n"
            "EXPERIENCE\n- Shipped UPI mandate flows used by 40k merchants\n"
            "- Acting product owner for checkout across 4 pods\n\n"
            "EDUCATION\nB.Tech, NIT Surathkal, 2019\n"
        )
        r = client.post(
            "/api/profile/resume",
            files={"file": ("resume_abhinav.txt", io.BytesIO(cv.encode()), "text/plain")},
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["template"]["filename"] == "resume_abhinav.txt"
        assert body["template"]["columns"] == 1
        assert [s.upper() for s in body["template"]["section_order"]] == ["EXPERIENCE", "EDUCATION"]
        # No model available in tests, so it says so instead of inventing chunks.
        assert body["proposed"] == []
        assert body["note"]

    def test_an_unsupported_file_is_refused_with_a_sentence(self, client):
        r = client.post(
            "/api/profile/resume",
            files={"file": ("photo.png", io.BytesIO(b"\x89PNG"), "image/png")},
        )
        assert r.status_code == 422
        assert "pdf" in r.json()["detail"]

    def test_the_uploaded_file_lands_in_the_one_directory(self, client, home):
        client.post("/api/profile/resume",
                    files={"file": ("cv.txt", io.BytesIO(b"EXPERIENCE\n- did a thing"), "text/plain")})
        assert list((home / "files").glob("*cv.txt"))


class TestSettings:
    def test_toggling_a_source_persists(self, client):
        client.patch("/api/settings/sources", json={"source": "jobspy", "enabled": False})
        sources = {s["key"]: s for s in client.get("/api/settings").json()["sources"]}
        assert sources["jobspy"]["enabled"] is False

    def test_an_unknown_source_is_refused(self, client):
        r = client.patch("/api/settings/sources", json={"source": "carrier-pigeon", "enabled": True})
        assert r.status_code == 422

    def test_daily_off_by_default_and_arms_when_switched_on(self, client):
        body = client.get("/api/settings").json()
        assert body["schedule"]["daily_enabled"] is False
        assert body["schedule"]["armed"] is False
        r = client.patch("/api/settings/daily", json={"enabled": True, "hour": 7, "minute": 0}).json()
        assert r["daily_enabled"] is True and r["armed"] is True and r["next_run"]
        off = client.patch("/api/settings/daily", json={"enabled": False}).json()
        assert off["armed"] is False

    def test_export_returns_every_table(self, client):
        body = client.get("/api/settings/export").json()
        for table in ("profile", "chunks", "jobs", "applications", "audit_log"):
            assert table in body

    def test_purge_everything_returns_to_first_run(self, client):
        client.post("/api/profile/chunks", json={"text": "something"})
        r = client.post("/api/settings/purge?scope=everything").json()
        assert r["first_run"] is True
        assert client.get("/api/profile/chunks").json()["total"] == 0


class TestTracker:
    def test_log_move_and_the_one_bump_rule(self, client):
        card = client.post("/api/applications", json={
            "title": "PM, Payments", "company_name": "Razorpay", "channel": "referral"
        }).json()
        assert card["created"] is True
        cid = card["card"]["id"]

        again = client.post("/api/applications", json={
            "title": "PM, Payments", "company_name": "Razorpay", "channel": "referral"
        }).json()
        assert again["created"] is False, "applying twice must be impossible by construction"

        moved = client.patch(f"/api/applications/{cid}", json={"status": "interview"}).json()
        assert moved["card"]["status"] == "interview"

        stale = client.patch(f"/api/applications/{cid}", json={"status": "offer", "version": 1})
        assert stale.status_code == 409

    def test_a_bump_is_refused_before_day_four(self, client):
        cid = client.post("/api/applications", json={
            "title": "SDE II", "company_name": "Flipkart"
        }).json()["card"]["id"]
        r = client.get(f"/api/applications/{cid}/bump")
        assert r.status_code == 422
        assert "day" in r.json()["detail"]

    def test_classify_without_a_model_still_answers(self, client):
        r = client.post("/api/tracker/classify", json={
            "text": "Unfortunately we have decided not to move forward with your application."
        })
        assert r.status_code == 200
        body = r.json()
        assert body["label"] == "rejection"
        assert "pattern" in body["how"]

    def test_classify_never_moves_a_card_on_its_own(self, client):
        cid = client.post("/api/applications", json={
            "title": "PM, Payments", "company_name": "Razorpay"
        }).json()["card"]["id"]
        body = client.post("/api/tracker/classify", json={
            "text": "Hi, we would love to schedule an interview with you at Razorpay next week."
        }).json()
        assert body["proposal"] is not None
        assert body["proposal"]["to_status"] == "interview"
        board = client.get("/api/tracker").json()
        applied = next(c for c in board["columns"] if c["key"] == "applied")
        assert any(card["id"] == cid for card in applied["cards"]), "the card must not have moved"


class TestOnboarding:
    def test_state_reports_progress_honestly(self, client):
        s = client.get("/api/onboarding/state").json()
        assert s == {**s, "onboarded": False, "has_profile": False, "has_chunks": False,
                     "has_chips": False, "has_hunted": False}

    def test_seeding_companies_is_idempotent(self, client):
        first = client.post("/api/onboarding/seed-companies").json()["added"]
        second = client.post("/api/onboarding/seed-companies").json()["added"]
        assert first > 0 and second == 0

    def test_complete_flips_the_flag(self, client):
        client.post("/api/onboarding/complete")
        assert client.get("/api/onboarding/state").json()["onboarded"] is True


class TestGenerationDegradesHonestly:
    def test_no_brain_is_a_sentence_not_a_crash(self, client, db, user):
        from app.config import get_settings
        from app.db.models import Job

        real = get_settings().user_id
        db.add(Job(user_id=real, title="PM", company_name="Razorpay", source="greenhouse",
                   source_url="https://x/1", dedupe_key="g1"))
        db.commit()
        job_id = client.get("/api/today").json()["queue"][0]["id"]
        client.post("/api/profile/chunks", json={"text": "Shipped UPI flows for 40k merchants"})
        r = client.post(f"/api/jobs/{job_id}/resume", json={"layout": "mirror"})
        assert r.status_code == 503
        assert "Claude" in r.json()["detail"] or "ANTHROPIC_API_KEY" in r.json()["detail"]

    def test_coaching_is_gated_to_startup_roles(self, client, db):
        from app.config import get_settings
        from app.db.models import Job

        real = get_settings().user_id
        db.add(Job(user_id=real, title="SDE", company_name="BigCo", source="greenhouse",
                   source_url="https://x/2", dedupe_key="g2", is_startup=False))
        db.commit()
        job_id = client.get("/api/today").json()["queue"][0]["id"]
        r = client.post(f"/api/jobs/{job_id}/coach")
        assert r.status_code == 422
        assert "startup" in r.json()["detail"]


class TestTheProposalIsClickable:
    """A classification returned a proposal carrying the version from BEFORE it recorded
    the reply, so accepting it always came back 409 and the card never moved. Found by
    walking the flow rather than by reading the code, so it is a check now."""

    def test_accepting_a_proposed_move_actually_moves_the_card(self, client):
        cid = client.post("/api/applications", json={
            "title": "PM, Payments", "company_name": "Razorpay"
        }).json()["card"]["id"]

        body = client.post("/api/tracker/classify", json={
            "text": "Hi, we would love to schedule an interview with you at Razorpay next week."
        }).json()
        proposal = body["proposal"]
        assert proposal is not None and proposal["to_status"] == "interview"

        # Exactly what the nudge's accept button sends.
        r = client.patch(f"/api/applications/{proposal['application_id']}",
                         json={"status": proposal["to_status"], "version": proposal["version"]})
        assert r.status_code == 200, r.text
        assert r.json()["card"]["status"] == "interview"

        board = client.get("/api/tracker").json()
        interview = next(c for c in board["columns"] if c["key"] == "interview")
        assert any(c["id"] == cid for c in interview["cards"])

    def test_a_genuinely_stale_version_is_still_rejected(self, client):
        cid = client.post("/api/applications", json={
            "title": "SDE II", "company_name": "Flipkart"
        }).json()["card"]["id"]
        client.patch(f"/api/applications/{cid}", json={"status": "talks"})
        r = client.patch(f"/api/applications/{cid}", json={"status": "offer", "version": 1})
        assert r.status_code == 409
