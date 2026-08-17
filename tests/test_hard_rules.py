"""The eight non-negotiables from BUILD_PLAN_v1.md section 2, one test class each.

These are product invariants, not preferences. Each one fails the build rather than a
code review. Every check here was proven by failing it once before being trusted.
"""
from __future__ import annotations

import ast
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "app"
PY = sorted(APP.rglob("*.py"))
JS = sorted((ROOT / "web" / "js").rglob("*.js"))


def sources() -> list[tuple[pathlib.Path, str]]:
    return [(p, p.read_text(encoding="utf-8")) for p in PY]


# ------------------------------------------------------------------ 1. nothing sends


class TestRule1NothingIsEverSentAutomatically:
    def test_no_smtp_anywhere(self):
        """There is no send path. Not a disabled one, not a guarded one: none."""
        offenders = []
        for path, text in sources():
            for mod in ("smtplib", "aiosmtplib", "yagmail", "sendgrid", "mailgun", "postmark"):
                if re.search(rf"\b(?:import|from)\s+{mod}\b", text):
                    offenders.append(f"{path.relative_to(ROOT)} imports {mod}")
        assert not offenders, offenders

    def test_no_send_capable_functions(self):
        """A function named send_* that reaches the network would be the seam a future
        change slips through. There is none."""
        offenders = []
        for path, text in sources():
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if re.fullmatch(r"send(_\w+)?|deliver(_\w+)?|submit_application", node.name):
                        offenders.append(f"{path.relative_to(ROOT)}:{node.lineno} def {node.name}")
        assert not offenders, offenders

    def test_gmail_connector_is_read_only(self):
        text = (APP / "connectors" / "gmail.py").read_text(encoding="utf-8")
        assert "import imaplib" in text
        # Imports, not prose: the docstring names smtplib in order to say it is absent.
        imported = {
            n.name.split(".")[0]
            for node in ast.walk(ast.parse(text))
            if isinstance(node, ast.Import)
            for n in node.names
        } | {
            node.module.split(".")[0]
            for node in ast.walk(ast.parse(text))
            if isinstance(node, ast.ImportFrom) and node.module
        }
        assert "smtplib" not in imported
        assert "imaplib" in imported
        assert "readonly=True" in text
        # The only IMAP verbs used. STORE, APPEND, COPY and EXPUNGE all mutate.
        for verb in ("store(", "append(", "copy(", "expunge(", "uid("):
            assert f"conn.{verb}" not in text, f"gmail connector calls {verb}"

    def test_nudges_propose_and_never_execute(self):
        """Every completion nudge offers accept AND decline, at the same weight."""
        ui = (ROOT / "web" / "js" / "components" / "ui.js").read_text(encoding="utf-8")
        assert 'data-act="yes"' in ui and 'data-act="no"' in ui


# ------------------------------------------------------- 2. no authenticated write


class TestRule2NoAuthenticatedWriteSurface:
    CONNECTORS = sorted((APP / "connectors").glob("*.py"))

    def test_every_connector_declares_its_reach(self):
        for path in self.CONNECTORS:
            if path.name in ("__init__.py", "base.py"):
                continue
            text = path.read_text(encoding="utf-8")
            assert "READ_ONLY = True" in text, f"{path.name} does not declare READ_ONLY"
            assert "AUTHENTICATED" in text, f"{path.name} does not declare AUTHENTICATED"

    def test_only_one_module_may_post_to_a_third_party(self):
        """Workday expresses a search as a POST body. That is the only mutating verb in
        the codebase and it goes through one auditable function."""
        offenders = []
        for path, text in sources():
            if path.name == "base.py":
                continue
            for verb in ("client.post(", "client.put(", "client.patch(", "client.delete(",
                         "httpx.post(", "httpx.put(", "httpx.patch(", "httpx.delete("):
                if verb in text:
                    offenders.append(f"{path.relative_to(ROOT)} calls {verb}")
        assert not offenders, offenders

    def test_the_one_post_sends_no_credentials(self):
        text = (APP / "connectors" / "base.py").read_text(encoding="utf-8")
        block = text[text.index("def post_json"):]
        for word in ("auth=", "Authorization", "cookies=", "api_key", "token="):
            assert word not in block, f"post_json carries {word}"

    def test_no_oauth_write_scopes(self):
        for path, text in sources():
            assert "gmail.send" not in text, path
            assert "mail.google.com/" not in text, path


# ------------------------------------------------- 3. never drop, always a reason


class TestRule3NeverDropOnAQualitySignal:
    def test_schema_forbids_a_filtered_job_without_a_reason(self, db, user):
        from sqlalchemy.exc import IntegrityError

        from app.db.models import Job

        db.add(Job(user_id=user, title="x", company_name="y", source="greenhouse",
                   source_url="https://x/1", dedupe_key="k1", filtered_out=True,
                   filtered_reason=None))
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

    def test_a_flagged_job_is_stored_not_dropped(self, db, user, raw_job):
        from app.db.models import Job
        from app.services import hunt

        agency = raw_job(company_name="TalentBridge Staffing Solutions", title="Backend Engineer",
                         source_url="https://x/2")
        hunt._store(db, user, [agency], {"families": [], "exclude": []}, "", None)
        rows = db.query(Job).all()
        assert len(rows) == 1, "a flagged job must be stored, never dropped"
        assert rows[0].filtered_out is True
        assert rows[0].filtered_reason and "agency" in rows[0].filtered_reason

    def test_every_flag_carries_a_readable_reason(self, raw_job):
        from app.ingestion import flags

        job = raw_job(company_name="Acme Recruitment Consultancy")
        found = flags.all_flags(job, repost_count=5)
        assert found
        for f in found:
            assert f.reason and len(f.reason) > 10 and not f.reason.isupper()

    def test_a_failing_source_is_reported_not_hidden(self, db, user):
        from app.db.models import IngestionRun
        from app.services import settings_svc

        db.add(IngestionRun(user_id=user, source="jobspy", status="failed",
                            error="Naukri did not answer"))
        db.flush()
        rows = {r["key"]: r for r in settings_svc.source_status(db, user)}
        assert rows["jobspy"]["status"] == "failed"
        assert rows["jobspy"]["error"]


# ---------------------------------------------- 4. every number traces or is gone


class TestRule4EveryNumberTracesToTheKnowledgeBase:
    CHUNKS = [
        {"id": 3, "title": "UPI autopay, 40k merchants",
         "body": "Shipped UPI mandate flows; verified metric: 40k merchants live.",
         "tech": "payments UPI product"},
        {"id": 7, "title": "Checkout PO rotation, 4 pods",
         "body": "Acting product owner for checkout; weekly experiment reviews across 4 pods.",
         "tech": "product experimentation"},
    ]

    def test_an_invented_number_never_survives(self):
        from app.services import verify

        check = verify.verify_bullet("Improved payment success rate by 12%", self.CHUNKS)
        assert check.ok is False
        assert "12%" in (check.reason or "")

    def test_a_wrong_number_never_survives(self):
        from app.services import verify

        check = verify.verify_bullet("Led a team of 12 engineers", self.CHUNKS)
        assert check.ok is False

    def test_a_traced_number_does_survive(self):
        from app.services import verify

        check = verify.verify_bullet(
            "Shipped UPI mandate flows used by 40k merchants, cutting drop-off at approval",
            self.CHUNKS,
        )
        assert check.ok is True
        assert "KB #3" in check.traced_to

    def test_an_untraceable_line_is_rejected_with_a_reason(self):
        from app.services import verify

        accepted, rejected = verify.verify_all(
            ["Managed vendor negotiations across procurement"], self.CHUNKS
        )
        assert accepted == []
        assert rejected[0]["reason"]

    def test_devanagari_numerals_are_compared_as_numbers(self):
        """Ported from career-ops: a CV that spells its numbers in another script used
        to produce zero claims and pass a gate that had checked nothing."""
        from app.services import verify

        assert verify.extract_claims("४० merchants")


# ---------------------------------------- 5. relevance filters at ingestion only


class TestRule5RelevanceFiltersAtIngestion:
    def test_the_read_side_never_re_judges_relevance(self):
        """jobs.py reads `filtered_out`. If it ever imports the relevance module or
        calls seniority or role_family, the decision has moved to query time."""
        text = (APP / "services" / "jobs.py").read_text(encoding="utf-8")
        for banned in ("from app.ingestion import relevance", "relevance.check",
                       "role_family.classify", "seniority.classify"):
            assert banned not in text, f"jobs.py does {banned} at query time"

    def test_the_door_writes_the_verdict(self, db, user, raw_job):
        from app.db.models import Job
        from app.services import hunt

        criteria = {"families": ["product"], "exclude": [], "cities": [], "prefer": []}
        hunt._store(db, user, [raw_job(title="Senior Backend Engineer")], criteria, "", None)
        row = db.query(Job).one()
        # Stored, with the verdict already decided, before anything queried it.
        assert row.filtered_out is True
        assert row.filtered_reason

    def test_changing_chips_rescored_at_write_time(self):
        """The chips endpoint rescores in one place, so no screen can show a score
        computed against criteria the user has since edited."""
        text = (APP / "api" / "today.py").read_text(encoding="utf-8")
        assert "scoring_svc.rescore_needed" in text


# ------------------------------------------------- 6. a source link is never empty


class TestRule6SourceLinkNeverEmpty:
    def test_a_connector_cannot_build_a_job_without_a_link(self):
        from app.connectors.base import RawJob

        with pytest.raises(ValueError):
            RawJob(source="x", external_id="1", title="t", company_name="c", source_url="")

    def test_the_schema_refuses_an_empty_link(self, db, user):
        from sqlalchemy.exc import IntegrityError

        from app.db.models import Job

        db.add(Job(user_id=user, title="x", company_name="y", source="greenhouse",
                   source_url="", dedupe_key="k2"))
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

    # Board payload with one linkless posting and one good one, in each vendor's shape.
    LINKLESS = {
        "greenhouse": ({"jobs": [{"id": 1, "title": "A"},
                                 {"id": 2, "title": "B", "absolute_url": "https://x/2"}]}, "json"),
        "lever": ([{"id": "1", "text": "A"},
                   {"id": "2", "text": "B", "hostedUrl": "https://x/2"}], "json"),
        "ashby": ({"jobs": [{"id": 1, "title": "A"},
                            {"id": 2, "title": "B", "jobUrl": "https://x/2"}]}, "json"),
        "smartrecruiters": ({"content": [{"name": "A"},
                                         {"id": "2", "name": "B"}]}, "json"),
        "recruitee": ({"offers": [{"id": 1, "title": "A"},
                                  {"id": 2, "title": "B", "careers_url": "https://x/2"}]}, "json"),
        "workable": ({"jobs": [{"shortcode": "a", "title": "A"},
                               {"shortcode": "b", "title": "B", "url": "https://x/2"}]}, "json"),
    }

    def test_a_linkless_posting_is_skipped_not_crashed(self, monkeypatch):
        """A board row with no link is dropped by the connector rather than ending the
        whole fetch, and it can never reach storage, because RawJob refuses to exist
        without one."""
        import importlib

        from app.connectors import base

        for name, (payload, _kind) in self.LINKLESS.items():
            mod = importlib.import_module(f"app.connectors.{name}")
            monkeypatch.setattr(mod, "get_json", lambda *a, **k: payload)
            got = mod.fetch("token", company_name="Acme")
            assert all(j.source_url for j in got), f"{name} produced a job with no link"
            assert len(got) == 1, f"{name} kept {len(got)} rows, expected only the linked one"


# ------------------------------------------- 7. the ladder ends in a dash, always


class TestRule7WaysInLadderEndsInADash:
    def _job(self, db, user, **kw):
        from app.db.models import Job

        base = dict(user_id=user, title="PM, Payments", company_name="Razorpay",
                    source="greenhouse", source_url="https://boards.greenhouse.io/x/1",
                    dedupe_key="w1", description="", is_startup=False)
        base.update(kw)
        job = Job(**base)
        db.add(job)
        db.flush()
        return job

    def test_five_rungs_always(self, db, user):
        from app.services import ways_in

        rungs = ways_in.build(db, user, self._job(db, user))
        assert [r["rung"] for r in rungs] == [1, 2, 3, 4, 5]

    def test_an_empty_rung_is_a_dash_never_a_sentence(self, db, user):
        from app.services import ways_in

        rungs = ways_in.build(db, user, self._job(db, user, description="", is_startup=False))
        empty = [r for r in rungs if r["action"] == "none"]
        assert empty, "a job with no contacts must produce at least one dash rung"
        for r in empty:
            assert r["value"] == ways_in.DASH
            assert "nobody found" not in r["detail"].lower()
            assert "no results" not in r["detail"].lower()

    def test_a_guessed_email_is_labelled_a_guess(self, db, user):
        from app.services import ways_in

        job = self._job(db, user, apply_url="https://careers.razorpay.com/jobs/1", dedupe_key="w2")
        rungs = ways_in.build(db, user, job)
        pattern = [r for r in rungs if r["confidence"] == "pattern"]
        assert pattern and "guess" in pattern[0]["detail"]

    def test_a_verified_email_comes_from_the_posting(self, db, user):
        from app.services import ways_in

        job = self._job(db, user, dedupe_key="w3",
                        description="Write to priya@razorpay.com to hear more.")
        rungs = ways_in.build(db, user, job)
        assert rungs[0]["confidence"] == "verified"
        assert rungs[0]["value"] == "priya@razorpay.com"


# --------------------------------------- 8. never a cheap model for your own name


class TestRule8NeverACheapModelForYourName:
    ARTIFACTS = ["generate_cv", "steer_bullet", "opener", "coach", "readback",
                 "ats_assess", "criteria_decide"]

    def test_artifact_tasks_route_to_the_artifact_model(self, home):
        from app.ai import client
        from app.config import get_settings

        for task in self.ARTIFACTS:
            assert client.model_for(task) == get_settings().model_artifact

    def test_a_cheap_model_is_refused_for_an_artifact(self):
        from app.ai import client

        with pytest.raises(ValueError):
            client.assert_not_cheap("generate_cv", "claude-haiku-4-5-20251001")
        with pytest.raises(ValueError):
            client.assert_not_cheap("opener", "some-mini-model")

    def test_no_cheap_model_id_appears_in_the_codebase(self):
        offenders = []
        for path, text in sources():
            if path.name == "client.py":
                continue  # the refusal list itself lives there
            for cheap in ("haiku", "gpt-4o-mini", "-mini", "-nano", "flash"):
                if cheap in text.lower():
                    offenders.append(f"{path.relative_to(ROOT)} mentions {cheap}")
        assert not offenders, offenders

    def test_every_artifact_call_site_uses_an_artifact_task_name(self):
        """A new generation feature that passes a task name not on the list would
        silently get the base model. This asserts the call sites stay on the list."""
        names = set()
        for path, text in sources():
            for m in re.finditer(r"complete(?:_json)?\(\s*[\"'](\w+)[\"']", text):
                names.add(m.group(1))
        from app.ai import client

        # Extraction from the user's own document is not an artifact with their name on
        # it: it produces facts they then review. It still runs on the base model, which
        # is a full-size model, so rule 8 holds either way.
        extraction = {"parse_cv", "classify_reply"}
        artifact_like = {
            n for n in names - extraction
            if any(k in n for k in ("cv", "bullet", "opener", "coach", "readback", "ats"))
        }
        missing = artifact_like - client.ARTIFACT_TASKS
        assert not missing, f"these carry the user's name but route to the base model: {missing}"

    def test_the_base_model_is_not_a_cheap_one_either(self, home):
        """Rule 8 is about the user's name, but nothing in this app runs on a small
        model at all. If that ever changes it should be a deliberate edit here."""
        from app.ai import client
        from app.config import get_settings

        base = get_settings().model_base.lower()
        assert not any(c in base for c in client.CHEAP_MODELS)
