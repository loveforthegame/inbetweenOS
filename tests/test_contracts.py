"""Contract tests: any number rendered in two places is asserted equal.

Carried from round 2, where the page claimed nine chunks over six rendered rows. The
fix at schema level was to store the factors rather than recompute them; these are the
tests that prove the fix holds.
"""
from __future__ import annotations

import pytest

from app.db.models import Job, KbChunk
from app.scoring import formula
from app.services import jobs as jobs_svc
from app.services import preferences, profile as profile_svc, scoring_svc


def make_job(db, user, **kw):
    base = dict(
        user_id=user,
        title="Product Manager, Payments",
        company_name="Razorpay",
        source="greenhouse",
        source_url="https://boards.greenhouse.io/razorpay/jobs/1",
        dedupe_key=kw.pop("key", "c1"),
        location="Bengaluru, hybrid",
        description="We need payments, UPI and product strategy. Postgres a plus.",
        role_family="product",
        seniority="mid",
        years_min=3,
        years_max=5,
    )
    base.update(kw)
    job = Job(**base)
    db.add(job)
    db.flush()
    return job


@pytest.fixture
def seeded(db, user):
    # A band and a family, so the role factor is actually computed here. Without them it
    # goes unavailable and every sum-to-the-score test below passes without touching it.
    profile_svc.update(db, user, {"experience_band": "2-4 years", "role_families": ["product"]})
    profile_svc.add_chunk(db, user, title="UPI autopay, 40k merchants",
                          body="Shipped UPI mandate flows; verified metric: 40k merchants live.",
                          tech="payments UPI product", embed=False)
    profile_svc.add_chunk(db, user, title="Checkout PO rotation, 4 pods",
                          body="Acting product owner for checkout across 4 pods.",
                          tech="product experimentation", embed=False)
    preferences.replace_all(db, user, [
        {"kind": "role", "label": "product", "value": {"families": ["product"]}},
        {"kind": "where", "label": "Bengaluru", "value": {"cities": ["Bengaluru"], "remote": False}},
        {"kind": "prefer", "label": "startups", "value": {"term": "startups"}},
    ])
    return make_job(db, user)


class TestTheScoreIsOneNumber:
    def test_five_factors_sum_to_the_score(self, db, user, seeded):
        match = scoring_svc.score_job(db, user, seeded)
        live = [f for f in match.factors["factors"] if f["available"]]
        assert sum(f["points"] for f in live) == match.score

    def test_weights_sum_to_one_hundred(self, db, user, seeded):
        match = scoring_svc.score_job(db, user, seeded)
        live = [f for f in match.factors["factors"] if f["available"]]
        assert sum(f["weight"] for f in live) == 100

    def test_the_queue_ring_and_the_kit_table_read_the_same_row(self, db, user, seeded):
        scoring_svc.score_job(db, user, seeded)
        today = jobs_svc.today(db, user)
        row = next(r for r in today["queue"] if r["id"] == seeded.id)
        kit = jobs_svc.kit(db, user, seeded.id)
        assert row["score"] == kit["score"]
        assert row["factors_summary"] == kit["why_summary"]
        # And the table the kit prints adds up to the ring the queue prints.
        live = [f for f in kit["factors"]["factors"] if f["available"]]
        assert sum(f["points"] for f in live) == row["score"]

    def test_the_score_is_read_never_recomputed(self, db, user, seeded):
        """Mutating the stored row changes what BOTH screens show. If either recomputed
        instead of reading, one of them would disagree."""
        match = scoring_svc.score_job(db, user, seeded)
        match.score = 42
        db.flush()
        today = jobs_svc.today(db, user)
        kit = jobs_svc.kit(db, user, seeded.id)
        assert next(r for r in today["queue"] if r["id"] == seeded.id)["score"] == 42
        assert kit["score"] == 42

    def test_an_unavailable_factor_is_marked_not_zeroed(self):
        score, factors = formula.score(
            job={"title": "PM", "description": "payments"},
            required=["payments"], preferred=[], kb_text="payments UPI",
            criteria={}, similarity=None,
        )
        sim = next(f for f in factors["factors"] if f["key"] == "similarity")
        assert sim["available"] is False
        assert factors["renormalised"] is True
        assert sim["note"]
        live = [f for f in factors["factors"] if f["available"]]
        assert sum(f["points"] for f in live) == score


class TestChunkCountMatchesRenderedRows:
    def test_count_equals_rows(self, db, user, client):
        for i in range(4):
            profile_svc.add_chunk(db, user, title=f"chunk {i}", embed=False)
        db.commit()
        # The API is what the screen reads, so assert on the API payload.
        from app.config import get_settings

        real_user = get_settings().user_id
        for i in range(3):
            profile_svc.add_chunk(db, real_user, title=f"real {i}", embed=False)
        db.commit()
        r = client.get("/api/profile/chunks").json()
        assert r["total"] == len(r["chunks"])
        p = client.get("/api/profile").json()
        assert p["chunk_count"] == r["total"]


class TestFilteredCountMatchesRenderedRows:
    def test_drawer_count_equals_drawer_rows(self, db, user):
        make_job(db, user, key="f1", filtered_out=True, filtered_reason="your chip: no service companies")
        make_job(db, user, key="f2", filtered_out=True, filtered_reason="ghost job, posted 3x in 90 days")
        make_job(db, user, key="f3")
        today = jobs_svc.today(db, user)
        assert today["counts"]["filtered"] == len(today["filtered"])
        assert today["counts"]["queue"] == len(today["queue"])

    def test_every_filtered_row_has_a_reason_the_ui_can_print(self, db, user):
        make_job(db, user, key="f4", filtered_out=True, filtered_reason="dead link, the board answers 404")
        today = jobs_svc.today(db, user)
        for row in today["filtered"]:
            assert row["reason"] and row["reason"].strip()
            assert row["source_url"]


class TestBoardCountsMatchCards:
    def test_column_counts_equal_card_counts(self, db, user):
        from app.services import applications

        for i in range(3):
            applications.log_application(db, user, title=f"Role {i}", company_name=f"Co {i}")
        board = applications.board(db, user)
        assert sum(c["count"] for c in board["columns"]) == board["total"]
        for col in board["columns"]:
            assert col["count"] == len(col["cards"])

    def test_a_rate_with_no_sends_says_so_rather_than_showing_zero(self, db, user):
        from app.services import applications

        rates = applications.reply_rates(db, user)
        for r in rates:
            assert r["rate"] is None
            assert "nothing sent" in r["note"]
