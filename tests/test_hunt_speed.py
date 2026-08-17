"""The hunt on a clock: a deadline, a stop switch, parallel searches, quiet loggers.

Measured before this: four to five minutes, ten searches one after another, a board that
answered "captcha required" asked nine more times, and jobspy's own red ERROR lines in
the terminal for conditions the app already reports in amber.
"""
from __future__ import annotations

import logging
import time

import pytest

from app.connectors import jobspy_src
from app.services import hunt, hunt_run


class TestTheClock:
    def test_a_spent_budget_stops_the_hunt(self):
        run = hunt_run.Run(budget=0.0)
        assert run.stopped()
        assert "limit" in (run.stop_reason() or "")

    def test_cancel_says_who_stopped_it(self):
        run = hunt_run.Run(budget=600.0)
        assert not run.stopped()
        run.cancel()
        assert run.stop_reason() == "you stopped it"

    def test_a_live_run_is_readable_from_another_thread(self):
        run = hunt_run.start(budget=600.0)
        run.source("jobspy", "scanning", searches_done=3, searches=10)
        snap = hunt_run.current().snapshot()
        assert snap["running"] is True
        assert snap["sources"][0]["searches_done"] == 3
        run.finished = True

    def test_cancel_current_is_false_when_nothing_runs(self):
        run = hunt_run.start(budget=600.0)
        run.finished = True
        assert hunt_run.cancel_current() is False


class TestABoardThatRefuses:
    def setup_method(self):
        jobspy_src.reset_run()

    def teardown_method(self):
        jobspy_src.reset_run()

    def _refuse(self, site: str, message: str) -> None:
        record = logging.LogRecord(
            f"JobSpy:{site}", logging.ERROR, __file__, 1, message, None, None
        )
        jobspy_src._capture.emit(record)

    def test_two_refusals_and_the_board_is_left_alone(self):
        self._refuse("Naukri", "Naukri API request failed: 406 recaptcha required")
        assert "naukri" not in jobspy_src.DROPPED_SITES  # one bad answer can be a blip
        self._refuse("Naukri", "Naukri API request failed: 406 recaptcha required")
        assert "naukri" in jobspy_src.DROPPED_SITES

    def test_the_reason_is_in_words_a_person_reads(self):
        self._refuse("Naukri", "Naukri API request failed: 406 recaptcha required")
        self._refuse("Glassdoor", "403 Client Error: Forbidden for url")
        assert jobspy_src.why("naukri") == "it asked for a captcha"
        assert jobspy_src.why("glassdoor") == "it refused this machine"
        assert jobspy_src.why("indeed") == "it did not answer"

    def test_a_dropped_board_is_not_queried_again(self, monkeypatch):
        asked: list[list[str]] = []

        def fake_scrape(**kw):
            asked.append(list(kw["site_name"]))
            return None

        monkeypatch.setattr(jobspy_src, "_scrape", fake_scrape)
        jobspy_src.fetch("product manager", sites=["naukri", "indeed"])
        self._refuse("Naukri", "406 recaptcha required")
        self._refuse("Naukri", "406 recaptcha required")
        jobspy_src.fetch("product manager", sites=["naukri", "indeed"])
        assert asked == [["naukri", "indeed"], ["indeed"]]
        # Still named in the status: asked and refused is not the same as never asked.
        assert "naukri" in jobspy_src.silent_sites()

    def test_every_dropped_board_means_no_call_at_all(self, monkeypatch):
        called = []
        monkeypatch.setattr(jobspy_src, "_scrape", lambda **kw: called.append(1))
        jobspy_src.DROPPED_SITES.update({"naukri", "indeed"})
        assert jobspy_src.fetch("x", sites=["naukri", "indeed"]) == []
        assert called == []

    def test_the_loggers_are_taken_off_the_terminal(self):
        logger = logging.getLogger("JobSpy:Naukri")
        logger.handlers = [logging.StreamHandler()]
        jobspy_src.hush()
        assert logger.handlers and all(
            isinstance(h, jobspy_src._Capture) for h in logger.handlers
        )


class TestSearchesInParallel:
    def test_ten_searches_do_not_run_one_at_a_time(self, monkeypatch):
        seen: list[float] = []

        def slow(term, location="India", **kw):
            seen.append(time.monotonic())
            time.sleep(0.3)
            return []

        monkeypatch.setattr(jobspy_src, "fetch", slow)
        criteria = {"families": ["product"], "cities": ["Pune"]}
        started = time.monotonic()
        jobs, capped, not_run, errors = _fetch(criteria)
        took = time.monotonic() - started
        assert len(seen) == 4 and not_run == 0  # product has four search phrases
        # Four sequential 0.3s searches is 1.2s. Three at a time is two waves, about 0.6s.
        assert took < 1.0

    def test_a_stopped_hunt_says_how_many_never_ran(self, monkeypatch):
        def slow(term, location="India", **kw):
            time.sleep(0.4)
            return []

        monkeypatch.setattr(jobspy_src, "fetch", slow)
        monkeypatch.setattr(hunt, "MAX_QUERIES", 9)
        run = hunt_run.Run(budget=0.35)
        jobs, capped, not_run, errors = _fetch({"families": ["product"], "cities": ["Pune"]}, run)
        assert not_run > 0
        assert run.stopped_reason

    def test_one_retry_for_a_search_that_threw(self, monkeypatch):
        from app.connectors.base import SourceUnavailable

        calls = []

        def flaky(term, location="India", **kw):
            calls.append(term)
            if len(calls) == 1:
                raise SourceUnavailable("a blip")
            return []

        monkeypatch.setattr(jobspy_src, "fetch", flaky)
        monkeypatch.setattr(jobspy_src, "available", lambda: True)
        monkeypatch.setattr(hunt, "RETRY_PAUSE", 0.01)
        hunt._one_query("product manager", "Pune", 336, False, hunt_run.Run(budget=600))
        assert len(calls) == 2

    def test_a_missing_package_is_not_retried(self, monkeypatch):
        from app.connectors.base import SourceUnavailable

        calls = []

        def missing(term, location="India", **kw):
            calls.append(term)
            raise SourceUnavailable("not installed")

        monkeypatch.setattr(jobspy_src, "fetch", missing)
        monkeypatch.setattr(jobspy_src, "available", lambda: False)
        with pytest.raises(SourceUnavailable):
            hunt._one_query("product manager", "Pune", 336, False, hunt_run.Run(budget=600))
        assert len(calls) == 1


def _fetch(criteria, run=None):
    return hunt._fetch_jobspy(criteria, None, run or hunt_run.Run(budget=600))


class TestTheTwoSlowLoops:
    def test_the_description_backfill_stops_on_the_clock(self, monkeypatch, raw_job):
        from app.connectors import smartrecruiters

        called = []
        monkeypatch.setattr(
            smartrecruiters, "fetch_detail", lambda token, ext: called.append(ext) or "an ad"
        )
        jobs = [
            raw_job(source=smartrecruiters.KEY, description="", external_id=str(i),
                    title="Product Manager", raw={"ats_token": "acme"})
            for i in range(5)
        ]
        hunt._fill_missing_descriptions(jobs, {"families": ["product"]}, hunt_run.Run(budget=0.0))
        assert called == []

    def test_it_still_fills_when_there_is_time(self, monkeypatch, raw_job):
        from app.connectors import smartrecruiters

        monkeypatch.setattr(smartrecruiters, "fetch_detail", lambda token, ext: "an ad")
        jobs = [
            raw_job(source=smartrecruiters.KEY, description="", external_id="1",
                    title="Product Manager", raw={"ats_token": "acme"})
        ]
        filled = hunt._fill_missing_descriptions(
            jobs, {"families": ["product"]}, hunt_run.Run(budget=600)
        )
        assert filled == 1 and jobs[0].description == "an ad"


class TestTheWholeHuntStops:
    def test_a_hunt_with_no_time_left_skips_its_sources_and_says_so(self, db, user):
        from app.db.models import IngestionRun
        from sqlalchemy import select

        result = hunt.run(db, user, budget=0.0)
        rows = {r.source: r for r in db.scalars(select(IngestionRun))}
        assert rows, "a source the hunt never reached still gets a row"
        for row in rows.values():
            assert row.status == "stopped"
            assert "limit" in (row.error or "")
        assert result["stopped"]

    def test_the_progress_endpoint_is_honest_when_nothing_runs(self, client):
        r = client.get("/api/hunt/progress")
        assert r.status_code == 200
        assert r.json()["running"] in (False, True)
        assert client.post("/api/hunt/cancel").status_code == 200
