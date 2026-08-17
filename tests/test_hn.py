"""The monthly "Ask HN: Who is hiring?" thread.

It is the half of the startup source that works on the first hunt, because it needs no
company board discovered. Payloads below are trimmed from the real August 2026 thread,
captured on 2026-08-17. No test here touches the network.
"""
from __future__ import annotations

import pytest

from app.connectors import hn
from app.connectors.base import SourceUnavailable

# Real search results, in the real order. The actual thread is fifth: taking the first hit
# reads two comments off a post that is merely *about* the thread.
SEARCH = {
    "hits": [
        {"objectID": "49309675", "title": "Ask HN: Have you worked with anyone from...", "author": "miroljub-petrov"},
        {"objectID": "49298538", "title": "Ask HN: Do you know how much head hunters cost?", "author": "mojomark"},
        {"objectID": "49213554", "title": "Show HN: Merge, AI-native code review", "author": "harshithl1777"},
        {"objectID": "49163218", "title": 'Ask HN: Why is the "Who is hiring?" post being re-aged?', "author": "ethanwillis"},
        {"objectID": "49156683", "title": "Ask HN: Who is hiring? (August 2026)", "author": "whoishiring"},
    ]
}

# HN escapes its own markup twice, and puts no newline between the header and the pitch.
THREAD = {
    "id": 49156683,
    "title": "Ask HN: Who is hiring? (August 2026)",
    "children": [
        {
            "id": 1, "author": "kcartmell", "created_at": "2026-08-03T15:00:59.000Z",
            "text": 'Snout <a href="https:&#x2F;&#x2F;snout.com&#x2F;jobs" rel="nofollow">'
                    'https:&#x2F;&#x2F;snout.com&#x2F;jobs</a> | Senior Product Engineer | '
                    'Remote US or Ontario, Canada | Full Time<p>Join us at Snout on our mission '
                    'to ensure no one ever has to make a health decision for their pet.',
        },
        {
            # The role is third, not second. Reading field two as the role called this "Full-Time".
            "id": 2, "author": "posthogger", "created_at": "2026-08-03T16:00:00.000Z",
            "text": 'PostHog | Full-Time | Technical Customer Success Manager | REMOTE (all remote)'
                    '<p>We are hiring. https:&#x2F;&#x2F;posthog.com&#x2F;careers',
        },
        {
            # No role anywhere in the header.
            "id": 3, "author": "shepherd", "created_at": "2026-08-03T17:00:00.000Z",
            "text": 'Shepherd (Series B) | ONSITE | San Francisco, CA<p>Come build with us. '
                    'https:&#x2F;&#x2F;shepherd.com&#x2F;careers',
        },
        {
            # Only a link to HN itself and a recruiter's LinkedIn, so no job link at all.
            "id": 4, "author": "noline", "created_at": "2026-08-03T18:00:00.000Z",
            "text": 'SomeCo | Engineer | Remote<p>See <a href="https:&#x2F;&#x2F;news.ycombinator.com'
                    '&#x2F;item?id=1">the thread</a> and https:&#x2F;&#x2F;linkedin.com&#x2F;in&#x2F;someone',
        },
        {
            # No pipes at all. Free prose with a link.
            "id": 5, "author": "loose", "created_at": "2026-08-03T19:00:00.000Z",
            "text": 'Sumble is the newco from the founders of Kaggle https:&#x2F;&#x2F;sumble.com'
                    '&#x2F;jobs<p>We are small.',
        },
        {
            # The role is the LAST header field, so with no header boundary the pitch merges
            # straight into it. This is the case that proves the <p> split is load bearing.
            "id": 8, "author": "lastfield", "created_at": "2026-08-03T21:00:00.000Z",
            "text": 'Acme Corp | REMOTE | Data Engineer<p>We are building the future of '
                    'analytics and we would love to hear from you. https:&#x2F;&#x2F;acme.com&#x2F;jobs',
        },
        # The poster's own scaffolding comments are not jobs.
        {"id": 6, "author": "whoishiring", "created_at": "2026-08-03T14:00:00.000Z",
         "text": "Please state the location. https:&#x2F;&#x2F;example.com"},
        {"id": 7, "author": "empty", "created_at": "2026-08-03T20:00:00.000Z", "text": ""},
    ],
}


@pytest.fixture
def offline(monkeypatch):
    def fake(url, **kw):
        return SEARCH if "search" in url else THREAD

    monkeypatch.setattr(hn, "get_json", fake)


class TestFindingTheThread:
    def test_it_is_found_by_its_author_not_by_being_first(self, offline):
        """The search returns four posts about the thread before the thread. Taking the first
        hit read two comments off "Have you worked with anyone from..."."""
        assert hn.find_thread() == ("49156683", "Ask HN: Who is hiring? (August 2026)")

    def test_a_search_with_no_hiring_thread_says_so(self, monkeypatch):
        monkeypatch.setattr(hn, "get_json", lambda url, **kw: {"hits": SEARCH["hits"][:4]})
        with pytest.raises(SourceUnavailable) as exc:
            hn.find_thread()
        assert "whoishiring" in str(exc.value)

    def test_an_empty_search_says_so(self, monkeypatch):
        monkeypatch.setattr(hn, "get_json", lambda url, **kw: {"hits": []})
        with pytest.raises(SourceUnavailable):
            hn.find_thread()

    def test_a_thread_with_no_comments_says_so(self, monkeypatch):
        monkeypatch.setattr(
            hn, "get_json",
            lambda url, **kw: SEARCH if "search" in url else {"id": 1, "children": None},
        )
        with pytest.raises(SourceUnavailable):
            hn.fetch()


class TestReadingAPost:
    def test_the_header_stops_where_the_pitch_starts(self, offline):
        """HN puts no newline between them, and `strip_html` turns the opening <p> into a
        space, so splitting on lines produced a role of "Full Time Join us at Snout on our
        mission to ensure no one ever has to make a health decision"."""
        # Directly, because going through _parse hides it: _pick_role is robust enough to
        # still find the role when the pitch has merged onto the end of the header.
        assert hn._header("Acme | Data Engineer<p>We are building the future.") == "Acme | Data Engineer"

        jobs = {j.raw["hn_author"]: j for j in hn.fetch()}
        assert jobs["kcartmell"].title == "Senior Product Engineer"
        assert "Join us at Snout" not in jobs["kcartmell"].title
        assert "Join us at Snout" in jobs["kcartmell"].description

        # And the case that actually breaks without the split, where the role is the last
        # header field so the pitch runs straight into it.
        assert jobs["lastfield"].title == "Data Engineer"
        assert "building the future" not in jobs["lastfield"].title

    def test_the_role_is_found_wherever_it_sits(self, offline):
        """PostHog puts the employment type second and the role third."""
        jobs = {j.raw["hn_author"]: j for j in hn.fetch()}
        assert jobs["posthogger"].title == "Technical Customer Success Manager"
        assert jobs["posthogger"].company_name == "PostHog"

    def test_company_location_and_remote_are_read(self, offline):
        jobs = {j.raw["hn_author"]: j for j in hn.fetch()}
        snout = jobs["kcartmell"]
        assert snout.company_name == "Snout"
        assert snout.location == "Remote US or Ontario, Canada"
        assert snout.remote is True
        assert jobs["shepherd"].remote is False

    def test_a_double_escaped_link_is_unescaped(self, offline):
        jobs = {j.raw["hn_author"]: j for j in hn.fetch()}
        assert jobs["kcartmell"].source_url == "https://snout.com/jobs"

    def test_free_prose_with_no_pipes_still_becomes_a_job(self, offline):
        jobs = {j.raw["hn_author"]: j for j in hn.fetch()}
        loose = jobs["loose"]
        assert loose.source_url == "https://sumble.com/jobs"
        # Claiming to know the company from that line would be inventing one.
        assert loose.company_name == "from Hacker News"

    def test_a_post_whose_only_links_are_hn_and_linkedin_is_skipped(self, offline):
        """Hard rule 6: no link to the job, no job. A recruiter's profile is not a posting."""
        assert "noline" not in {j.raw["hn_author"] for j in hn.fetch()}

    def test_the_posters_own_comments_are_not_jobs(self, offline):
        assert hn.POSTER not in {j.raw["hn_author"] for j in hn.fetch()}

    def test_an_empty_comment_is_skipped(self, offline):
        assert "empty" not in {j.raw["hn_author"] for j in hn.fetch()}

    def test_every_job_is_flagged_as_a_startup_and_dated(self, offline):
        jobs = hn.fetch()
        assert jobs, "the fixture has real posts in it"
        assert all(j.is_startup for j in jobs)
        assert all(j.posted_at is not None for j in jobs)
        assert all(j.source == "hn" for j in jobs)

    def test_the_thread_it_came_from_is_recorded(self, offline):
        assert hn.fetch()[0].raw["thread"] == "Ask HN: Who is hiring? (August 2026)"

    def test_the_limit_holds(self, offline):
        assert len(hn.fetch(limit=2)) <= 2


class TestTellingARoleFromAJobType:
    @pytest.mark.parametrize("text", [
        "Full Time", "Full-Time", "Contract", "REMOTE", "REMOTE (worldwide)", "ONSITE",
        "onsite (SF)", "Hybrid", "remote only", "Internship", "$120k",
    ])
    def test_a_job_type_is_not_a_role(self, text):
        assert hn._EMPLOYMENT.match(text), f"{text!r} should not be able to become a title"

    @pytest.mark.parametrize("text", [
        "Senior Product Engineer", "Software Engineer", "Technical Customer Success Manager",
        "Founding Deep Learning Engineer", "Content Strategist",
    ])
    def test_a_real_role_survives(self, text):
        assert not hn._EMPLOYMENT.match(text)
        assert hn._pick_role([text]) == text

    def test_it_reaches_past_the_job_type_to_find_the_role(self):
        assert hn._pick_role(["Full-Time", "Staff Software Engineer", "REMOTE"]) == "Staff Software Engineer"

    def test_with_no_role_in_the_header_it_returns_something_rather_than_nothing(self):
        """About six posts in two hundred name no role at all. Kept rather than dropped: the
        whole post goes into the description and the door classifies on both."""
        assert hn._pick_role(["ONSITE", "San Francisco, CA"]) == "ONSITE"


class TestHowTheHuntSeesIt:
    def test_it_is_attributed_to_the_startup_source(self):
        from app.services.hunt import SOURCE_GROUP

        assert SOURCE_GROUP["hn"] == "startup_feeds"

    def test_a_forum_post_loses_every_duplicate(self):
        """A person typing in a thread is the weakest source there is. The link still works,
        so the job is not dropped, it just never wins a tie."""
        from app.ingestion.dedupe import rank

        assert rank("greenhouse") > rank("remoteok") > rank("indeed") > rank("hn")

    def test_the_toggle_names_it(self):
        from app.services.settings_svc import GROUP_BY_KEY

        assert "Hacker News" in GROUP_BY_KEY["startup_feeds"]["name"]
