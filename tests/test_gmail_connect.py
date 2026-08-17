"""Gmail alerts: the credential, and the parsing.

Round 3 left this connector reachable only through two environment variables, so nobody
ever got past the credential and the parsing below was never run once. Both halves are
covered here, and no test in this file touches the network.
"""
from __future__ import annotations

import pytest

from app.connectors import gmail
from app.connectors.base import SourceUnavailable
from app.services import secrets


# ------------------------------------------------------------------ the credential


class TestTheCredential:
    def test_spaces_are_taken_out(self):
        """Google shows the password in four groups. imaplib hands the spaces to the
        server, which then refuses the login, and the person has no way to know why."""
        assert secrets.normalise_app_password("abcd efgh ijkl mnop") == "abcdefghijklmnop"
        assert secrets.normalise_app_password("  abcdefghijklmnop\n") == "abcdefghijklmnop"
        assert secrets.normalise_app_password("") == ""

    def test_round_trip(self, home):
        assert secrets.get_gmail() == ("", "")
        assert gmail.configured() is False

        secrets.set_gmail(" me@gmail.com ", "abcd efgh ijkl mnop")
        assert secrets.get_gmail() == ("me@gmail.com", "abcdefghijklmnop")
        assert gmail.configured() is True

        assert secrets.clear_gmail() is True
        assert secrets.get_gmail() == ("", "")
        assert secrets.clear_gmail() is False

    def test_the_screen_never_shows_the_password(self, home):
        secrets.set_gmail("me@gmail.com", "abcdefghijklmnop")
        shown = secrets.gmail_masked()
        assert shown == "me@gmail.com"
        # Not even four letters of it. Sixteen with four revealed is a shorter guess, and
        # the address alone already says which inbox this is.
        assert "abcd" not in shown
        assert "mnop" not in shown

    def test_the_environment_wins(self, home, monkeypatch):
        """Someone who exported it in this shell meant it, and a file written weeks ago
        should not quietly override that. Same rule as the API key."""
        secrets.set_gmail("saved@gmail.com", "aaaaaaaaaaaaaaaa")
        monkeypatch.setenv("INBETWEEN_GMAIL_USER", "shell@gmail.com")
        monkeypatch.setenv("INBETWEEN_GMAIL_APP_PASSWORD", "bbbb bbbb bbbb bbbb")
        assert secrets.get_gmail() == ("shell@gmail.com", "bbbbbbbbbbbbbbbb")

    def test_no_credential_says_so_without_a_network_call(self, home):
        result = gmail.check()
        assert result["ok"] is False
        assert result["kind"] == "not_connected"
        assert "not connected" in result["error"]
        with pytest.raises(SourceUnavailable):
            gmail.fetch()

    def test_a_refusal_is_readable(self):
        """imaplib puts a bytes repr in the exception, so the screen was being shown
        b'[AUTHENTICATIONFAILED] Invalid credentials (Failure)', prefix and quotes."""
        assert gmail._readable(Exception("b'[AUTHENTICATIONFAILED] Invalid credentials'")) == (
            "[AUTHENTICATIONFAILED] Invalid credentials"
        )
        assert gmail._readable(Exception("plain words")) == "plain words"

    def test_a_refusal_names_all_three_causes(self):
        """A wrong password, 2-Step Verification off, and a work account whose admin
        blocks app passwords all come back from Google as the same three words. We cannot
        tell them apart, so the message must not pick one and be wrong."""
        for phrase in ("address", "2-Step Verification", "work account"):
            assert phrase in gmail.REFUSED


# --------------------------------------------------------------------- the parsing


REAL_LINKS = {
    "linkedin_alert": "https://www.linkedin.com/comm/jobs/view/4012345678/?trackingId=abc%3D",
    "naukri_alert": "https://www.naukri.com/job-listings-product-manager-cred-bangalore-170825900123",
    "indeed_clk": "https://in.indeed.com/rc/clk?jk=8b1f2c3d4e5f6a7b&fccid=1234&vjs=3",
    "indeed_pagead": "https://in.indeed.com/pagead/clk?mo=r&ad=abcdef&vjs=3",
    "indeed_viewjob": "https://in.indeed.com/viewjob?jk=8b1f2c3d4e5f6a7b&from=jobalert",
    "glassdoor_listing": "https://www.glassdoor.co.in/job-listing/product-manager-cred-JV_IC1234.htm",
    "glassdoor_partner": "https://www.glassdoor.co.in/partner/jobListing.htm?pos=101&jobListingId=100200300",
    "instahyre": "https://www.instahyre.com/job/123456/senior-product-manager-at-cred?ref=alert",
    "careers": "https://cred.club/careers/openings/senior-pm",
}

NOT_A_JOB = {
    "see_all": "https://www.linkedin.com/comm/jobs/search?keywords=product%20manager",
    "collections": "https://www.linkedin.com/jobs/collections/recommended/?discover=true",
    "unsubscribe": "https://www.linkedin.com/comm/psettings/email-unsubscribe?midToken=x",
    "browse": "https://www.naukri.com/jobs-in-bangalore?src=jobalert",
}


class TestWhichLinksAreJobs:
    @pytest.mark.parametrize("name", sorted(REAL_LINKS))
    def test_every_shape_a_real_alert_uses_is_kept(self, name):
        """Indeed puts /rc/clk or /pagead/clk in its alerts and Glassdoor uses
        jobListing.htm. Leaving those out meant two of the five senders arrived and
        produced nothing at all."""
        assert gmail._job_links(REAL_LINKS[name]) == [REAL_LINKS[name]]

    @pytest.mark.parametrize("name", sorted(NOT_A_JOB))
    def test_a_page_that_lists_jobs_is_not_a_job(self, name):
        """"See all jobs" matched /jobs/ and became a row in the queue carrying the
        email's subject as its title."""
        assert gmail._job_links(NOT_A_JOB[name]) == []

    def test_hrefs_are_read_first(self):
        text = f"Senior Product Manager\n{REAL_LINKS['careers']}"
        out = gmail._job_links(text, [REAL_LINKS["linkedin_alert"]])
        assert out[0] == REAL_LINKS["linkedin_alert"]
        assert REAL_LINKS["careers"] in out

    def test_the_same_link_twice_is_one_job(self):
        url = REAL_LINKS["indeed_clk"]
        assert gmail._job_links(f"{url} {url}", [url]) == [url]

    def test_an_escaped_href_is_unescaped(self):
        raw = "https://in.indeed.com/viewjob?jk=abc&amp;from=jobalert"
        assert gmail._job_links("", [raw]) == ["https://in.indeed.com/viewjob?jk=abc&from=jobalert"]

    def test_twelve_at_most(self):
        many = [f"https://in.indeed.com/viewjob?jk={i}" for i in range(30)]
        assert len(gmail._job_links("", many)) == 12


def _email(html: str | None = None, text: str | None = None) -> object:
    import email as email_mod
    from email.message import EmailMessage

    msg = EmailMessage()
    msg["Subject"] = "Product Manager jobs for you"
    msg["From"] = "jobalerts-noreply@linkedin.com"
    if text is not None and html is not None:
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")
    elif html is not None:
        msg.set_content(html, subtype="html")
    else:
        msg.set_content(text or "")
    return email_mod.message_from_bytes(msg.as_bytes())


class TestReadingTheBody:
    def test_an_html_only_alert_keeps_its_links(self):
        """The whole defect. strip_html keeps what a person can see and throws attributes
        away, so an alert whose links live only in href arrived as a wall of job titles
        with no way to open any of them."""
        html = (
            '<div><table><tr><td>'
            f'<a href="{REAL_LINKS["linkedin_alert"]}">Senior Product Manager</a></td></tr>'
            f'<tr><td><a href=\'{REAL_LINKS["indeed_clk"]}\'>Group PM</a></td></tr></table>'
            '<style>a{color:red}</style></div>'
        )
        body, hrefs = gmail._body_text(_email(html=html))

        assert "Senior Product Manager" in body
        assert REAL_LINKS["linkedin_alert"] not in body, "hrefs are not in the visible text"
        assert REAL_LINKS["linkedin_alert"] in hrefs

        links = gmail._job_links(body, hrefs)
        assert links == [REAL_LINKS["linkedin_alert"], REAL_LINKS["indeed_clk"]]

    def test_a_plain_text_alert_still_works(self):
        body, hrefs = gmail._body_text(_email(text=f"Senior PM\n{REAL_LINKS['naukri_alert']}\n"))
        assert hrefs == []
        assert gmail._job_links(body, hrefs) == [REAL_LINKS["naukri_alert"]]

    def test_both_parts_are_read(self):
        body, hrefs = gmail._body_text(
            _email(text=f"open {REAL_LINKS['careers']}", html=f'<a href="{REAL_LINKS["instahyre"]}">x</a>')
        )
        links = gmail._job_links(body, hrefs)
        assert REAL_LINKS["instahyre"] in links
        assert REAL_LINKS["careers"] in links


# ------------------------------------------------------------------- the endpoints


class TestConnectingFromTheScreen:
    def test_it_is_not_connected_on_a_first_run(self, client):
        g = client.get("/api/settings").json()["gmail"]
        assert g["connected"] is False
        assert g["address"] == ""
        assert g["verified"] is None
        assert g["window_days"] == 7
        # The card needs somewhere to send a person, and it is not a hardcoded string in
        # the frontend.
        assert g["password_url"].startswith("https://myaccount.google.com/")
        assert "naukri.com" in g["best_senders"]

    def test_a_credential_that_does_not_sign_in_is_not_kept(self, client, monkeypatch):
        """The rule the brain key already follows. A saved password that fails on the
        first hunt is worse than none, because the screen says connected while the hunt
        quietly loses two boards."""
        monkeypatch.setattr(
            gmail, "check", lambda: {"ok": False, "kind": "refused", "error": gmail.REFUSED}
        )
        r = client.put("/api/settings/gmail/key", json={"user": "me@gmail.com", "password": "nope"})
        assert r.status_code == 422
        assert "2-Step Verification" in r.json()["detail"]
        assert secrets.get_gmail() == ("", ""), "a refused password must not be left behind"
        assert client.get("/api/settings").json()["gmail"]["connected"] is False

    def test_a_failed_paste_does_not_cost_the_one_that_worked(self, client, monkeypatch):
        secrets.set_gmail("working@gmail.com", "aaaaaaaaaaaaaaaa")
        monkeypatch.setattr(
            gmail, "check", lambda: {"ok": False, "kind": "refused", "error": gmail.REFUSED}
        )
        client.put("/api/settings/gmail/key", json={"user": "typo@gmail.com", "password": "bbbb"})
        assert secrets.get_gmail() == ("working@gmail.com", "aaaaaaaaaaaaaaaa")

    def test_a_credential_that_works_is_kept_and_counted(self, client, monkeypatch):
        monkeypatch.setattr(gmail, "check", lambda: {
            "ok": True, "kind": "signed_in", "error": "", "days": 7, "total": 12,
            "counts": {"naukri.com": 9, "linkedin.com": 3}, "senders": ["naukri.com", "linkedin.com"],
            "missing_best": [],
        })
        r = client.put(
            "/api/settings/gmail/key",
            json={"user": "me@gmail.com", "password": "abcd efgh ijkl mnop"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["check"]["total"] == 12
        assert body["gmail"]["connected"] is True
        assert body["gmail"]["address"] == "me@gmail.com"
        # The spaces Google shows are gone, or the login would have been refused.
        assert secrets.get_gmail()[1] == "abcdefghijklmnop"

    def test_an_empty_field_is_asked_for_rather_than_saved(self, client):
        r = client.put("/api/settings/gmail/key", json={"user": "me@gmail.com", "password": "   "})
        assert r.status_code == 422
        assert "16" in r.json()["detail"]

    def test_signed_in_with_nothing_to_read_is_not_a_failure(self, client, monkeypatch):
        """A perfect sign in to an inbox with no alerts finds nothing, and reporting that
        as a failure sends someone hunting for a bug that is not there."""
        monkeypatch.setattr(gmail, "check", lambda: {
            "ok": True, "kind": "no_alerts", "error": "", "days": 7, "total": 0,
            "counts": {s: 0 for s in gmail.ALERT_SENDERS}, "senders": [],
            "missing_best": list(gmail.UNREACHABLE_DIRECTLY),
        })
        r = client.put("/api/settings/gmail/key", json={"user": "me@gmail.com", "password": "aaaa"})
        assert r.status_code == 200
        assert r.json()["check"]["kind"] == "no_alerts"
        assert secrets.get_gmail()[0] == "me@gmail.com", "it signed in, so it is connected"

    def test_disconnecting_forgets_it(self, client, monkeypatch):
        secrets.set_gmail("me@gmail.com", "aaaaaaaaaaaaaaaa")
        monkeypatch.setattr(gmail, "LAST_CHECK", {"ok": True, "total": 4})
        r = client.delete("/api/settings/gmail/key")
        assert r.json()["removed"] is True
        assert r.json()["gmail"]["connected"] is False
        assert secrets.get_gmail() == ("", "")

    def test_the_check_endpoint_reports_without_a_credential(self, client):
        r = client.post("/api/settings/gmail/check")
        assert r.status_code == 200
        assert r.json()["check"]["kind"] == "not_connected"

    def test_the_onboarding_step_gets_the_same_status(self, client):
        """The card is on the Connections step too, and a payload it cannot read leaves a
        blank panel with no way to connect."""
        state = client.get("/api/onboarding/state").json()
        assert state["gmail"]["connected"] is False
        assert state["gmail"]["password_url"]

    def test_a_hunt_with_gmail_on_but_nothing_connected_says_what_to_do(self, client, db, user):
        """Not a stack trace, and not a green light either. The row has to name the fix."""
        from app.services import settings_svc

        settings_svc.set_toggle(db, user, "gmail", True)
        db.commit()
        with pytest.raises(SourceUnavailable) as exc:
            gmail.fetch()
        assert "Connect it in Settings" in str(exc.value)


class TestTheSecretsFileStillHoldsBothAndLeaksNeither:
    def test_the_two_secrets_do_not_overwrite_each_other(self, home):
        secrets.set_api_key("sk-ant-api03-abcdefghijklmnop")
        secrets.set_gmail("me@gmail.com", "abcdefghijklmnop")
        assert secrets.get_api_key() == "sk-ant-api03-abcdefghijklmnop"
        assert secrets.get_gmail() == ("me@gmail.com", "abcdefghijklmnop")
        secrets.clear_gmail()
        assert secrets.get_api_key() == "sk-ant-api03-abcdefghijklmnop"

    def test_an_export_never_carries_the_inbox(self, client):
        """The reason this lives in a file and not a row. An export is meant to hand
        someone your data, not your inbox."""
        secrets.set_gmail("me@gmail.com", "abcdefghijklmnop")
        dump = client.get("/api/settings/export").text
        assert "abcdefghijklmnop" not in dump
        assert "gmail_app_password" not in dump
