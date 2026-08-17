"""When nothing gets through, name the chip that is in the way.

Measured on a real first run: 3487 jobs seen, 184 of them product roles, and every single
one dropped. 38 were rejected only for being in Bengaluru while the chip said Pune. The app
stored all 3364 reasons and showed none of them, saying "widen a chip or hunt again".
"""
from __future__ import annotations

import pytest
from sqlalchemy import select

from app.db.models import Job, Preference
from app.services import preferences, unblock


def _job(db, user, **kw):
    eid = kw.pop("eid", "x")
    fields = dict(
        user_id=user, source="greenhouse",
        title="Product Manager", company_name="PhonePe", location="Bengaluru",
        source_url=f"https://boards.greenhouse.io/phonepe/{eid}", description="Own the roadmap.",
        dedupe_key=kw.pop("key", "k1"), role_family="product",
        filtered_out=True, filtered_reason="in Bengaluru, your chip asks for Pune or remote",
    )
    fields.update(kw)
    row = Job(**fields)
    db.add(row)
    db.flush()
    return row


def _chips(db, user, chips):
    preferences.replace_all(db, user, chips)
    db.flush()


PUNE_ONLY = [
    {"kind": "role", "label": "product", "value": {"families": ["product"]}},
    {"kind": "where", "label": "Pune", "value": {"cities": ["Pune"], "remote": False}},
]


class TestNamingTheBlockingChip:
    def test_it_finds_the_city_that_is_in_the_way(self, db, user):
        _chips(db, user, PUNE_ONLY)
        for i in range(5):
            _job(db, user, eid=f"b{i}", key=f"kb{i}", location="Bengaluru")

        out = unblock.suggestions(db, user)
        add = [s for s in out if s["key"] == "add_city:Bengaluru"]
        assert add and add[0]["jobs"] == 5
        assert add[0]["action"] == "Add Bengaluru"

    def test_the_number_is_measured_not_counted_off_the_reason(self, db, user):
        """Counting the reason text said 38 on the real data. Re-running the door said 21,
        because some of those also fail on years once the city passes. 21 is the number a
        button may promise, and it is why this measures instead of counting prose."""
        _chips(db, user, [
            *PUNE_ONLY,
            {"kind": "experience", "label": "up to 4 yrs", "value": {"years_max": 4}},
        ])
        # These three pass on both counts once Bengaluru is allowed.
        for i in range(3):
            _job(db, user, eid=f"ok{i}", key=f"kok{i}", description="2 to 4 years of experience.")
        # These two carry a Bengaluru reason, and still ask for far more experience than the
        # chip allows. A naive count off the reason text would promise five.
        for i in range(2):
            _job(db, user, eid=f"sr{i}", key=f"ksr{i}", description="12+ years of experience required.")

        add = [s for s in unblock.suggestions(db, user) if s["key"] == "add_city:Bengaluru"]
        assert add, "Bengaluru should still be offered"
        assert add[0]["jobs"] == 3, "the senior two do not get through, so they are not promised"

    def test_a_single_job_is_not_worth_asking_about(self, db, user):
        _chips(db, user, PUNE_ONLY)
        _job(db, user, eid="lonely", key="klonely")
        assert [s for s in unblock.suggestions(db, user) if s["key"] == "add_city:Bengaluru"] == []

    def test_it_never_offers_to_drop_the_role_chip(self, db, user):
        """Dropping product would admit 700 sales jobs. True, and useless: the role chip is
        what the person came here to say."""
        _chips(db, user, PUNE_ONLY)
        for i in range(9):
            _job(db, user, eid=f"s{i}", key=f"ks{i}", title="Account Executive",
                 role_family="sales", filtered_reason="sales role, and your chip asks for product")
        assert unblock.suggestions(db, user) == []

    def test_nothing_rejected_means_nothing_to_suggest(self, db, user):
        _chips(db, user, PUNE_ONLY)
        assert unblock.suggestions(db, user) == []

    def test_the_headline_names_the_number(self):
        assert unblock.line([{"key": "k", "action": "Add Bengaluru", "jobs": 21}]) == (
            "Add Bengaluru and 21 more jobs get through."
        )
        assert unblock.line([{"key": "k", "action": "Add Pune", "jobs": 1}]).endswith("1 more job get through.")
        assert unblock.line([]) == ""

    def test_the_biggest_win_comes_first(self, db, user):
        _chips(db, user, [
            *PUNE_ONLY,
            {"kind": "freshness", "label": "posted in 5 days", "value": {"max_age_days": 5}},
        ])
        for i in range(6):
            _job(db, user, eid=f"c{i}", key=f"kc{i}", location="Bengaluru")
        out = unblock.suggestions(db, user)
        assert out[0]["jobs"] >= out[-1]["jobs"]


class TestMakingTheChange:
    def test_adding_a_city_keeps_the_label_and_the_value_agreeing(self, db, user):
        """A label that disagrees with the value it describes is a bug this project already
        fixed once, in the pay chip."""
        _chips(db, user, PUNE_ONLY)
        unblock.apply(db, user, "add_city:Bengaluru")
        chip = db.scalar(select(Preference).where(Preference.kind == "where"))
        assert chip.value["cities"] == ["Pune", "Bengaluru"]
        assert chip.label == "Pune · Bengaluru"

    def test_the_label_keeps_remote_when_it_was_there(self, db, user):
        _chips(db, user, [
            {"kind": "role", "label": "product", "value": {"families": ["product"]}},
            {"kind": "where", "label": "Pune · remote-IN", "value": {"cities": ["Pune"], "remote": True}},
        ])
        unblock.apply(db, user, "add_city:Bengaluru")
        chip = db.scalar(select(Preference).where(Preference.kind == "where"))
        assert chip.label == "Pune · Bengaluru · remote-IN"

    def test_the_queue_refills_with_no_second_hunt(self, db, user):
        """Changing a chip re-runs the door over every stored job, so the ones this admits
        are back before the call returns."""
        _chips(db, user, PUNE_ONLY)
        job = _job(db, user, eid="bng", key="kbng", location="Bengaluru")
        assert job.filtered_out is True

        unblock.apply(db, user, "add_city:Bengaluru")
        db.refresh(job)
        assert job.filtered_out is False
        assert job.filtered_reason is None

    def test_turning_on_remote(self, db, user):
        _chips(db, user, PUNE_ONLY)
        unblock.apply(db, user, "remote")
        chip = db.scalar(select(Preference).where(Preference.kind == "where"))
        assert chip.value["remote"] is True
        assert chip.label == "Pune · remote-IN"

    def test_dropping_the_years_chip(self, db, user):
        _chips(db, user, [*PUNE_ONLY, {"kind": "experience", "label": "up to 4 yrs", "value": {"years_max": 4}}])
        unblock.apply(db, user, "years")
        assert db.scalar(select(Preference).where(Preference.kind == "experience")) is None

    def test_dropping_the_pay_floor(self, db, user):
        _chips(db, user, [*PUNE_ONLY, {"kind": "pay", "label": "₹25L+", "value": {"min": 2500000}}])
        unblock.apply(db, user, "pay")
        assert db.scalar(select(Preference).where(Preference.kind == "pay")) is None

    def test_relocation_is_added_once(self, db, user):
        _chips(db, user, PUNE_ONLY)
        unblock.apply(db, user, "relocation")
        unblock.apply(db, user, "relocation")
        rows = list(db.scalars(select(Preference).where(Preference.kind == "relocation")))
        assert len(rows) == 1

    def test_removing_one_exclude_leaves_the_others(self, db, user):
        _chips(db, user, [
            *PUNE_ONLY,
            {"kind": "exclude", "label": "consulting", "value": {"term": "consulting"}},
            {"kind": "exclude", "label": "crypto", "value": {"term": "crypto"}},
        ])
        unblock.apply(db, user, "exclude:consulting")
        left = {dict(c.value or {}).get("term") for c in db.scalars(select(Preference).where(Preference.kind == "exclude"))}
        assert left == {"crypto"}

    def test_an_unknown_change_is_refused(self, db, user):
        _chips(db, user, PUNE_ONLY)
        with pytest.raises(ValueError):
            unblock.apply(db, user, "delete_everything")
        with pytest.raises(ValueError):
            unblock.apply(db, user, "exclude:nothing-like-this")


def _seed(user, chips, jobs):
    """Its own short session, closed before the client opens one.

    Holding the `db` fixture open while a TestClient writes deadlocks SQLite with
    "database is locked", because that is two connections both wanting the write lock.
    """
    from app.db.session import session_scope

    with session_scope() as s:
        _chips(s, user, chips)
        for kw in jobs:
            _job(s, user, **kw)


class TestThroughTheApi:
    def test_the_button_works_end_to_end(self, migrated):
        from fastapi.testclient import TestClient

        from app.config import get_settings
        from app.main import app

        # The API's own user, not the `user` fixture. Seeding under a different id would
        # leave the endpoint looking at an empty queue for the wrong person.
        who = get_settings().user_id
        _seed(who, PUNE_ONLY, [{"eid": f"api{i}", "key": f"kapi{i}", "location": "Bengaluru"} for i in range(4)])
        client = TestClient(app)

        before = client.get("/api/today").json()
        assert before["counts"]["queue"] == 0
        offered = [s["key"] for s in before["unblock"]]
        assert "add_city:Bengaluru" in offered

        r = client.post("/api/unblock", json={"key": "add_city:Bengaluru"})
        assert r.status_code == 200
        body = r.json()
        assert body["changed"] == "added Bengaluru"
        assert body["counts"]["queue"] == 4, "the queue refills in the same call"
        assert body["unblock"] == [], "and the advice goes away"

    def test_a_nonsense_key_is_a_422_not_a_crash(self, client):
        assert client.post("/api/unblock", json={"key": "nope"}).status_code == 422
