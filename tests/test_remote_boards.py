"""The three keyless remote boards.

They are what makes a fresh clone useful. The aggregators need an optional package, Gmail
needs a password, and the company boards only cover the companies on your list. These need
nothing, so they are on by default and they have to be right.

Every payload below is trimmed from a real response captured on 2026-08-17. No test here
touches the network.
"""
from __future__ import annotations

import datetime as dt

import pytest

from app.connectors import remote_boards as rb
from app.connectors.base import SourceUnavailable

# The real first element of RemoteOK's feed is their legal notice, not a job.
REMOTEOK = [
    {"legal": "RemoteOK legal notice", "last_updated": "1786867203"},
    {
        "slug": "remote-staff-engineer-delinea-1136000", "id": "1136000", "epoch": "1786867203",
        "date": "2026-08-16T08:00:03+00:00", "company": "Delinea", "position": "Staff Engineer",
        "location": "Redwood City", "salary_min": 150000, "salary_max": 185000,
        "description": "<p>Build the platform.</p>", "tags": ["engineer"],
        "url": "https://remoteOK.com/remote-jobs/remote-staff-engineer-delinea-1136000",
        "apply_url": "https://remoteOK.com/remote-jobs/remote-staff-engineer-delinea-1136000",
    },
    {
        # The common case: pay not stated, which their feed sends as zero.
        "slug": "remote-ea-numeris-1136808", "id": "1136808", "epoch": "1786867203",
        "company": "Numeris", "position": "Executive Assistant", "location": "North York, Ontario",
        "salary_min": 0, "salary_max": 0, "description": "Support the team.",
        "url": "https://remoteOK.com/remote-jobs/remote-ea-numeris-1136808",
    },
    # No link, so not a job we can show.
    {"id": "9", "company": "Ghost", "position": "Nowhere", "url": ""},
]

HIMALAYAS = {
    "totalCount": 2,
    "jobs": [
        {
            "guid": "https://himalayas.app/companies/acme/jobs/pm",
            "applicationLink": "https://himalayas.app/companies/acme/jobs/pm",
            "title": "Product Manager", "companyName": "Acme", "companySlug": "acme",
            "locationRestrictions": ["United States"], "pubDate": 1786938365,
            "minSalary": 120000, "maxSalary": 160000, "description": "<p>Own it.</p>",
            "seniority": ["Mid-level"],
        },
        {
            "guid": "https://himalayas.app/companies/genuine-parts-company/jobs/dev",
            "applicationLink": "https://himalayas.app/companies/genuine-parts-company/jobs/dev",
            "title": "Content Developer",
            # A real row arrived with the company name literally "name".
            "companyName": "name", "companySlug": "genuine-parts-company",
            "locationRestrictions": [], "pubDate": 1786938365,
            "minSalary": None, "maxSalary": None, "excerpt": "Write the training.",
        },
    ],
}

WWR = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <item>
    <title>Thumbtack: Sr. Finance Manager</title>
    <region>Anywhere in the World</region>
    <country>Anywhere</country>
    <category>Management and Finance</category>
    <type>Full-Time</type>
    <description>&lt;p&gt;Own the numbers.&lt;/p&gt;</description>
    <pubDate>Mon, 17 Aug 2026 13:08:42 +0000</pubDate>
    <guid>https://weworkremotely.com/remote-jobs/thumbtack-sr-finance-manager</guid>
    <link>https://weworkremotely.com/remote-jobs/thumbtack-sr-finance-manager</link>
  </item>
  <item>
    <title>A title with no company prefix</title>
    <region>Europe Only</region>
    <pubDate>Sun, 16 Aug 2026 09:00:00 +0000</pubDate>
    <link>https://weworkremotely.com/remote-jobs/loose-one</link>
  </item>
  <item>
    <title>No Link Co: Nowhere</title>
    <region>Anywhere in the World</region>
  </item>
</channel></rss>"""


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr(rb, "get_json", lambda url, **kw: REMOTEOK if "remoteok" in url else HIMALAYAS)
    monkeypatch.setattr(rb, "get_text", lambda url, **kw: WWR)


class TestRemoteOK:
    def test_the_legal_notice_is_not_a_job(self, offline):
        jobs = rb.remoteok()
        assert all("legal" not in (j.raw or {}) for j in jobs)
        assert [j.title for j in jobs] == ["Staff Engineer", "Executive Assistant"]

    def test_a_salary_of_zero_is_unstated_not_zero(self, offline):
        """Read as zero it fails a pay floor and gets hidden as low paid. The truth is the
        pay is not stated, and hard rule 3 says say so rather than invent a number."""
        by_title = {j.title: j for j in rb.remoteok()}
        assert (by_title["Staff Engineer"].pay_min, by_title["Staff Engineer"].pay_max) == (150000, 185000)
        assert by_title["Executive Assistant"].pay_min is None
        assert by_title["Executive Assistant"].pay_max is None

    def test_a_job_with_no_link_is_dropped(self, offline):
        assert "Nowhere" not in [j.title for j in rb.remoteok()]

    def test_their_location_is_kept_so_the_door_can_judge_it(self, offline):
        """"Remote" and "remote from India" are different claims. Throwing the restriction
        away would tell the filter every one of these is open to anyone."""
        by_title = {j.title: j for j in rb.remoteok()}
        assert by_title["Executive Assistant"].location == "North York, Ontario"
        assert all(j.remote is True for j in rb.remoteok())

    def test_a_shape_that_is_not_a_list_says_so(self, monkeypatch):
        monkeypatch.setattr(rb, "get_json", lambda url, **kw: {"oops": True})
        with pytest.raises(SourceUnavailable):
            rb.remoteok()


class TestHimalayas:
    def test_a_country_restriction_becomes_the_location(self, offline):
        by_title = {j.title: j for j in rb.himalayas()}
        assert by_title["Product Manager"].location == "United States"

    def test_no_restriction_means_anywhere(self, offline):
        by_title = {j.title: j for j in rb.himalayas()}
        assert by_title["Content Developer"].location == "Anywhere in the World"

    def test_a_company_called_name_is_not_a_company(self, offline):
        by_title = {j.title: j for j in rb.himalayas()}
        assert by_title["Content Developer"].company_name == "genuine parts company"

    def test_the_date_is_read_from_the_epoch(self, offline):
        job = rb.himalayas()[0]
        assert job.posted_at is not None
        assert job.posted_at.tzinfo is not None

    def test_missing_pay_is_not_zero(self, offline):
        by_title = {j.title: j for j in rb.himalayas()}
        assert by_title["Content Developer"].pay_min is None


class TestWeWorkRemotely:
    def test_the_rss_date_is_read(self, offline):
        """Their dates are RFC822, which `parse_dt` does not read. Every one of these
        arrived with no date, so the freshness chip could not judge them at all."""
        jobs = rb.weworkremotely()
        assert all(j.posted_at is not None for j in jobs)
        first = jobs[0].posted_at
        assert (first.year, first.month, first.day) == (2026, 8, 17)
        assert first.tzinfo is not None

    def test_company_and_title_are_split(self, offline):
        job = rb.weworkremotely()[0]
        assert job.company_name == "Thumbtack"
        assert job.title == "Sr. Finance Manager"

    def test_a_title_with_no_company_still_becomes_a_job(self, offline):
        job = [j for j in rb.weworkremotely() if "loose-one" in j.source_url][0]
        assert job.company_name == "unknown"
        assert job.title == "A title with no company prefix"

    def test_the_region_is_the_location(self, offline):
        jobs = rb.weworkremotely()
        assert jobs[0].location == "Anywhere in the World"
        assert [j for j in jobs if "loose-one" in j.source_url][0].location == "Europe Only"

    def test_an_item_with_no_link_is_dropped(self, offline):
        assert "Nowhere" not in [j.title for j in rb.weworkremotely()]

    def test_a_feed_that_is_not_xml_says_so(self, monkeypatch):
        monkeypatch.setattr(rb, "get_text", lambda url, **kw: "<not xml")
        with pytest.raises(SourceUnavailable):
            rb.weworkremotely()


class TestAllThreeTogether:
    def test_one_board_going_quiet_is_not_the_source_failing(self, monkeypatch, offline):
        def dead():
            raise SourceUnavailable("RemoteOK answered 503")

        monkeypatch.setattr(rb, "remoteok", dead)
        jobs, errors = rb.fetch()
        assert jobs, "the other two still delivered"
        assert any("RemoteOK" in e for e in errors)
        assert not any(j.source == "remoteok" for j in jobs)

    def test_an_unexpected_crash_is_caught_by_name(self, monkeypatch, offline):
        def boom():
            raise RuntimeError("socket exploded")

        monkeypatch.setattr(rb, "himalayas", boom)
        jobs, errors = rb.fetch()
        assert any("Himalayas: RuntimeError" in e for e in errors)
        assert jobs

    def test_every_job_carries_a_link_and_is_marked_remote(self, offline):
        jobs, errors = rb.fetch()
        assert errors == []
        assert len(jobs) == 6, "two from each board"
        assert all(j.source_url for j in jobs)
        assert all(j.remote for j in jobs)
        assert {j.source for j in jobs} == {"remoteok", "himalayas", "weworkremotely"}

    def test_arbeitnow_is_deliberately_absent(self):
        """Its feed is the German market, in German. A source whose every row is rejected at
        the door reads on screen like a source that works."""
        text = rb.__doc__ or ""
        assert "Arbeitnow" in text, "the reason it is missing has to stay written down"
        assert not any("rbeitnow" in name for name, _ in rb.BOARDS)


class TestHowTheHuntSeesThem:
    def test_each_board_is_attributed_to_the_one_group(self):
        from app.services.hunt import SOURCE_GROUP

        for source in ("remoteok", "himalayas", "weworkremotely"):
            assert SOURCE_GROUP[source] == "remote_boards"

    def test_a_company_board_still_wins_a_duplicate(self):
        """These are real posting pages, so they beat a scraped aggregator. They are not the
        company's own board, so they lose to one."""
        from app.ingestion.dedupe import rank

        assert rank("greenhouse") > rank("remoteok") > rank("indeed")

    def test_the_group_is_on_by_default(self):
        from app.services.settings_svc import GROUP_BY_KEY

        assert GROUP_BY_KEY["remote_boards"]["default"] is True
