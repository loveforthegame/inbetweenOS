"""The Y Combinator feed, and the boundary that stops it duplicating the ats source.

Measured before this existed: the toggle queried 26 boards, all 26 already queried by
`ats`, returned 958 jobs and zero new boards, and not one job carried a YC source. It said
"Funded-company + YC feeds" with the YC logo. No test in this file touches the network.
"""
from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from app.connectors import yc
from app.connectors.base import SourceUnavailable
from app.db.models import Company
from app.ingestion import discover
from app.services import hunt


@pytest.fixture(autouse=True)
def _no_hacker_news(monkeypatch):
    """The startup source reads Hacker News as well as YC, and no test here may reach the
    network. Without this, every `_fetch_startup_feeds` test quietly fetched a live thread."""
    from app.connectors import hn

    monkeypatch.setattr(hn, "fetch", lambda *a, **kw: [])


def _co(name, *, team=100, where="Bengaluru, KA, India", hiring=True, status="Active", slug=None):
    return {
        "name": name, "slug": slug or name.lower(), "isHiring": hiring, "status": status,
        "team_size": team, "all_locations": where, "regions": [], "website": f"https://{name.lower()}.com",
    }


# ------------------------------------------------------------------- the directory


class TestReadingTheDirectory:
    def test_it_is_cached_so_a_hunt_does_not_pull_two_megabytes(self, home, monkeypatch):
        calls = []

        def fake(url, **kw):
            calls.append(url)
            return [_co("Razorpay")]

        monkeypatch.setattr(yc, "get_json", fake)
        first, origin = yc.hiring()
        assert origin == "fetched" and len(calls) == 1
        second, origin = yc.hiring()
        assert origin == "cached" and len(calls) == 1, "the second read must not hit the network"
        assert second == first

    def test_a_dead_feed_falls_back_to_the_cache_and_says_so(self, home, monkeypatch):
        """Yesterday's list of companies is worth far more than an empty hunt. Calling it
        today's would be the dishonest half, so the run row says which it used."""
        monkeypatch.setattr(yc, "get_json", lambda url, **kw: [_co("Meesho")])
        yc.hiring()
        yc._cache_path().touch()
        import os
        old = yc._cache_path().stat().st_mtime - (yc.CACHE_HOURS + 2) * 3600
        os.utime(yc._cache_path(), (old, old))

        def dead(url, **kw):
            raise SourceUnavailable("the feed answered 503")

        monkeypatch.setattr(yc, "get_json", dead)
        companies, origin = yc.hiring()
        assert companies[0]["name"] == "Meesho"
        assert "did not answer" in origin

    def test_a_dead_feed_with_no_cache_says_so_rather_than_returning_nothing(self, home, monkeypatch):
        def dead(url, **kw):
            raise SourceUnavailable("the feed answered 503")

        monkeypatch.setattr(yc, "get_json", dead)
        with pytest.raises(SourceUnavailable):
            yc.hiring()

    def test_a_corrupt_cache_is_a_reason_to_fetch_not_to_fail(self, home, monkeypatch):
        yc._cache_path().parent.mkdir(parents=True, exist_ok=True)
        yc._cache_path().write_text("{not json", encoding="utf-8")
        monkeypatch.setattr(yc, "get_json", lambda url, **kw: [_co("Groww")])
        companies, origin = yc.hiring()
        assert companies[0]["name"] == "Groww"
        assert origin == "fetched"

    def test_a_wrapped_payload_is_read_too(self, home, monkeypatch):
        """The mirror serves a list. Read whichever arrived rather than assuming, because
        a shape change that returns nothing silently is this project's oldest trap."""
        monkeypatch.setattr(yc, "get_json", lambda url, **kw: {"companies": [_co("Zeta")]})
        companies, _ = yc.hiring()
        assert companies[0]["name"] == "Zeta"


class TestWhichCompaniesAreWorthProbing:
    def test_a_company_not_hiring_is_skipped(self):
        assert yc.candidates([_co("Quiet", hiring=False)]) == []

    def test_a_dead_company_is_skipped(self):
        assert yc.candidates([_co("Gone", status="Inactive")]) == []

    def test_a_five_person_startup_is_skipped(self):
        """Discovery spends up to eighteen requests per company. A team of five three
        months out of a batch has no applicant tracking system to find."""
        assert yc.candidates([_co("Tiny", team=5)]) == []
        assert [c["name"] for c in yc.candidates([_co("Real", team=yc.MIN_TEAM)])] == ["Real"]

    def test_india_comes_first_then_remote_then_everywhere_else(self):
        got = yc.candidates([
            _co("BigUS", team=2000, where="San Francisco, CA, USA"),
            _co("SmallIndia", team=25, where="Pune, MH, India"),
            _co("BigIndia", team=900, where="Bengaluru, KA, India"),
            _co("RemoteUS", team=40, where="Remote"),
        ])
        # A company somewhere else is probed last, not never: the door decides on
        # location, not this list.
        assert [c["name"] for c in got] == ["BigIndia", "SmallIndia", "RemoteUS", "BigUS"]

    def test_remote_is_not_treated_as_india(self):
        """Measured on the real feed. Nearly every YC company lists Remote in its regions,
        so counting that as home ranked Stripe at 7000 people and Deel at 5000 above
        Razorpay, and the first six hunts would have been spent on companies whose jobs the
        door then rejects on location."""
        stripe = _co("Stripe", team=7000, where="San Francisco, CA, USA")
        stripe["regions"] = ["America / Canada", "Remote"]
        razorpay = _co("Razorpay", team=2700, where="Bengaluru, KA, India")
        assert yc.tier(razorpay) == 0
        assert yc.tier(stripe) == 1
        assert [c["name"] for c in yc.candidates([stripe, razorpay])] == ["Razorpay", "Stripe"]

    def test_missing_fields_do_not_crash_it(self):
        assert yc.candidates([{"isHiring": True}]) == []


class TestOneHuntsBatch:
    """Taking the top ten in tier order shipped a source that found nothing on the day it
    was switched on. Measured on the real feed: the ten highest ranked are Indian, and
    Razorpay, Cashfree and Drip Capital all run their own careers pages rather than any of
    the six systems discovery can read. It only started working around the sixth hunt."""

    INDIA = [_co(f"IN{i}", team=500 - i, where="Bengaluru, KA, India") for i in range(8)]
    BIG = [_co(f"US{i}", team=9000 - i * 100, where="San Francisco, CA, USA") for i in range(8)]

    def test_a_batch_is_half_india_and_half_the_biggest(self):
        pool = yc.candidates([*self.BIG, *self.INDIA])
        names = [c["name"] for c in yc.batch(pool, 10)]
        assert sum(1 for n in names if n.startswith("IN")) == 5
        assert sum(1 for n in names if n.startswith("US")) == 5

    def test_india_still_comes_first_inside_the_batch(self):
        pool = yc.candidates([*self.BIG, *self.INDIA])
        names = [c["name"] for c in yc.batch(pool, 10)]
        assert names[0].startswith("IN")
        assert names[:5] == ["IN0", "IN1", "IN2", "IN3", "IN4"]

    def test_a_short_side_does_not_waste_its_slots(self):
        """With one Indian company on the list, the other nine slots still get used."""
        pool = yc.candidates([*self.BIG, self.INDIA[0]])
        assert len(yc.batch(pool, 10)) == 9
        pool = yc.candidates(self.INDIA)
        assert len(yc.batch(pool, 10)) == 8

    def test_no_company_is_probed_twice_in_one_batch(self):
        pool = yc.candidates([*self.BIG, *self.INDIA])
        names = [c["name"] for c in yc.batch(pool, 12)]
        assert len(names) == len(set(names))

    def test_an_empty_pool_and_a_zero_size_are_both_fine(self):
        assert yc.batch([], 10) == []
        assert yc.batch(yc.candidates(self.INDIA), 0) == []


class TestRememberingAMiss:
    def test_a_company_with_no_board_is_not_probed_twice(self, home):
        assert yc.read_probed() == {}
        yc.remember_miss("tinyco")
        assert "tinyco" in yc.read_probed()
        yc.remember_miss("otherco")
        assert set(yc.read_probed()) == {"tinyco", "otherco"}

    def test_a_corrupt_memo_reads_as_empty(self, home):
        yc._probed_path().parent.mkdir(parents=True, exist_ok=True)
        yc._probed_path().write_text("[]", encoding="utf-8")
        assert yc.read_probed() == {}

    def test_the_memo_is_not_in_an_export(self, client):
        """It lives in a file, not a table, so it cannot ride along inside an export of
        somebody's job hunt."""
        yc.remember_miss("tinyco")
        assert "tinyco" not in client.get("/api/settings/export").text


# ----------------------------------------------------------------- growing the list


class TestGrowingTheList:
    def test_a_found_board_becomes_a_company_marked_yc(self, db, user, monkeypatch):
        monkeypatch.setattr(yc, "hiring", lambda force=False: ([_co("Vanta", team=400)], "fetched"))
        monkeypatch.setattr(
            discover, "discover",
            lambda name: discover.Found("ashby", "vanta", "https://jobs.ashbyhq.com/vanta", 12),
        )
        added, skipped, origin, errors = hunt._grow_yc_list(db, user)
        assert added == 1 and errors == []
        row = db.scalar(select(Company).where(Company.slug == "vanta"))
        assert (row.via, row.ats_kind, row.is_startup, row.curated) == ("yc", "ashby", True, False)
        assert row.logo_key == "ycombinator"

    def test_a_company_with_no_board_is_remembered_not_stored(self, db, user, monkeypatch):
        monkeypatch.setattr(yc, "hiring", lambda force=False: ([_co("Tinyco", team=30)], "fetched"))
        monkeypatch.setattr(discover, "discover", lambda name: None)
        added, _, _, _ = hunt._grow_yc_list(db, user)
        assert added == 0
        assert db.scalar(select(Company).where(Company.slug == "tinyco")) is None
        assert "tinyco" in yc.read_probed(), "or its eighteen requests get spent again next hunt"

    def test_a_company_already_on_your_list_is_not_probed(self, db, user, monkeypatch):
        db.add(Company(user_id=user, name="Razorpay", slug="razorpay", curated=True))
        db.flush()
        monkeypatch.setattr(yc, "hiring", lambda force=False: ([_co("Razorpay", team=2700)], "fetched"))
        monkeypatch.setattr(discover, "discover", lambda name: pytest.fail("probed a known company"))
        added, skipped, _, _ = hunt._grow_yc_list(db, user)
        assert (added, skipped) == (0, 0)

    def test_the_cap_holds_and_the_rest_is_counted_not_hidden(self, db, user, monkeypatch):
        many = [_co(f"Co{i}", team=100 + i) for i in range(hunt.YC_PROBES_PER_HUNT + 7)]
        monkeypatch.setattr(yc, "hiring", lambda force=False: (many, "fetched"))
        seen = []

        def probe(name):
            seen.append(name)
            return discover.Found("lever", name.lower(), f"https://jobs.lever.co/{name.lower()}", 3)

        monkeypatch.setattr(discover, "discover", probe)
        added, skipped, _, _ = hunt._grow_yc_list(db, user)
        assert added == hunt.YC_PROBES_PER_HUNT
        assert len(seen) == hunt.YC_PROBES_PER_HUNT
        assert skipped == 7, "a capped search must say what it did not reach"

    def test_a_dead_feed_is_an_error_not_a_crash(self, db, user, monkeypatch):
        def dead(force=False):
            raise SourceUnavailable("the feed answered 503")

        monkeypatch.setattr(yc, "hiring", dead)
        added, skipped, origin, errors = hunt._grow_yc_list(db, user)
        assert (added, skipped, origin) == (0, 0, "")
        assert "503" in errors[0]

    def test_one_bad_probe_does_not_end_the_hunt(self, db, user, monkeypatch):
        monkeypatch.setattr(yc, "hiring", lambda force=False: (
            [_co("Boom", team=100), _co("Fine", team=90)], "fetched"))

        def probe(name):
            if name == "Boom":
                raise RuntimeError("socket exploded")
            return discover.Found("lever", "fine", "https://jobs.lever.co/fine", 2)

        monkeypatch.setattr(discover, "discover", probe)
        added, _, _, errors = hunt._grow_yc_list(db, user)
        assert added == 1
        assert "Boom: RuntimeError" in errors


# ------------------------------------------------------- the boundary between sources


class TestTheTwoSourcesDoNotOverlap:
    def _two_companies(self, db, user):
        db.add(Company(user_id=user, name="Yours", slug="yours", ats_kind="lever",
                       ats_token="yours", curated=True, is_startup=True))
        db.add(Company(user_id=user, name="FromYC", slug="fromyc", ats_kind="ashby",
                       ats_token="fromyc", via="yc", is_startup=True))
        db.flush()

    def test_ats_leaves_the_yc_companies_alone(self, db, user, monkeypatch):
        """The whole defect, in one assertion. Before this, both sources queried every
        board, so switching the second one on added nothing at all."""
        self._two_companies(db, user)
        asked = []

        class Board:
            @staticmethod
            def fetch(token, company_name=None):
                asked.append(token)
                return []

        monkeypatch.setattr(discover, "fetcher_for", lambda kind: Board)
        _, count, _ = hunt._fetch_ats(db, user)
        assert asked == ["yours"]
        assert count == 1

    def test_the_yc_source_fetches_only_the_yc_companies(self, db, user, monkeypatch):
        self._two_companies(db, user)
        monkeypatch.setattr(yc, "hiring", lambda force=False: ([], "fetched"))
        asked = []

        class Board:
            @staticmethod
            def fetch(token, company_name=None):
                asked.append(token)
                return []

        monkeypatch.setattr(discover, "fetcher_for", lambda kind: Board)
        _, count, _ = hunt._fetch_startup_feeds(db, user)
        assert asked == ["fromyc"]
        assert count == 1

    def test_a_yc_job_is_marked_and_attributed_to_its_own_source(self, db, user, monkeypatch, raw_job):
        self._two_companies(db, user)
        monkeypatch.setattr(yc, "hiring", lambda force=False: ([], "fetched"))

        class Board:
            @staticmethod
            def fetch(token, company_name=None):
                return [raw_job(source="ashby", title="Product Manager", company_name="FromYC")]

        monkeypatch.setattr(discover, "fetcher_for", lambda kind: Board)
        jobs, _, _ = hunt._fetch_startup_feeds(db, user)
        assert len(jobs) == 1
        j = jobs[0]
        assert j.is_startup is True
        assert j.raw["source_group"] == "startup_feeds"
        # Without the slug, _store cannot resolve the Company row and the job loses its
        # logo and its company link.
        assert j.raw["company_slug"] == "fromyc"

    def test_the_toggle_says_what_it_does(self):
        from app.services import settings_svc

        row = settings_svc.GROUP_BY_KEY["startup_feeds"]
        assert "Y Combinator" in row["name"]
        # It promised funding data it never had, and a feed it never read.
        assert "Funded" not in row["name"]
        assert row["logos"] == ["ycombinator"]

    def test_a_run_that_reached_no_board_says_so_instead_of_looking_finished(self, db, user, monkeypatch):
        monkeypatch.setattr(yc, "hiring", lambda force=False: ([], "fetched"))
        jobs, boards, errors = hunt._fetch_startup_feeds(db, user)
        assert (jobs, boards) == ([], 0)

    def test_a_stale_list_is_reported_on_the_run(self, db, user, monkeypatch):
        monkeypatch.setattr(
            yc, "hiring", lambda force=False: ([], "yesterday's list, the feed did not answer")
        )
        _, _, errors = hunt._fetch_startup_feeds(db, user)
        assert any("yesterday" in e for e in errors)


class TestTheMigrationRan:
    def test_via_exists_on_a_migrated_database(self, db, user):
        """The suite runs the real migration rather than create_all, so a model change
        with no migration fails here instead of on a user's first launch."""
        db.add(Company(user_id=user, name="X", slug="x", via="yc"))
        db.flush()
        assert db.scalar(select(Company.via).where(Company.slug == "x")) == "yc"

    def test_an_existing_company_has_no_via(self, db, user):
        db.add(Company(user_id=user, name="Y", slug="y"))
        db.flush()
        assert db.scalar(select(Company.via).where(Company.slug == "y")) is None
