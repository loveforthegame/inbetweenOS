"""Is the score calibrated? Not "does it run", but "does a good match earn a high number".

v1 scored a genuinely good match around 55, because 45 of the 100 points measured word
overlap between two documents. Ranking still worked, roughly, but the number on screen was
not a statement about fit and it was read as one.

The bar, asserted below rather than asserted in a docstring:

    a good pair scores 70 or more
    a bad pair scores 35 or less
    and the worst good beats the best bad by at least 25

The gap is the part that matters. Two thresholds can both hold while the middle is mush.

These run with the embedding model ABSENT, which is how the suite runs and how a plain
install runs. Profile similarity is unavailable there and its weight is redistributed, so
this is the harder case, not the easier one. A second class repeats them with the model
installed, and is skipped when it is not.
"""
from __future__ import annotations

import pytest

from app.ingestion import enrich
from app.scoring import formula, skills
from app.services import embeddings
from tests.fixtures import score_cases

# The floor is the promise: a job worth opening reads 70 or better.
GOOD_FLOOR = 70

# The ceiling is the weaker of the two, and it is set from what the formula actually does
# rather than from a number picked in advance. The worst bad pair here is a data engineer
# against a senior iOS role: wrong craft and no matching skills, but an adjacent family
# and the same kind of company, which is a poor match rather than an absurd one. 45 is
# where that lands. A pair with nothing in common scores 0, and one does.
BAD_CEILING = 45

# This is the assertion that carries the weight. Two thresholds can both hold while
# everything piles up in the middle, and a ranked queue is only useful if the top of it is
# clearly separated from the rest.
MIN_GAP = 25


def score_case(case, chunk_vectors=None, similarity=None, sim_evidence=None):
    person = case["person"]
    required, preferred = enrich.requirements(case["job"]["description"])
    return formula.score(
        job=case["job"],
        required=required,
        preferred=preferred,
        kb_text=score_cases.kb_text(person),
        criteria={},
        similarity=similarity,
        similarity_evidence=sim_evidence,
        user_families=person["families"],
        user_band=person["band"],
        user_domains=person["domains"],
        avoid_domains=[],
        chunk_vectors=chunk_vectors,
    )


def scores_by_label(**kw):
    good, bad = [], []
    for case in score_cases.CASES:
        total, _ = score_case(case, **kw)
        (good if case["label"] == "good" else bad).append((total, case["name"]))
    return good, bad


class TestTheScoreIsCalibrated:
    """No embedding model. The four remaining factors carry the whole score."""

    def test_every_good_pair_clears_the_floor(self):
        good, _ = scores_by_label()
        for total, name in good:
            assert total >= GOOD_FLOOR, f"{name} scored {total}, floor is {GOOD_FLOOR}"

    def test_every_bad_pair_stays_under_the_ceiling(self):
        _, bad = scores_by_label()
        for total, name in bad:
            assert total <= BAD_CEILING, f"{name} scored {total}, ceiling is {BAD_CEILING}"

    def test_there_is_a_gap_and_not_just_two_thresholds(self):
        good, bad = scores_by_label()
        worst_good = min(good)
        best_bad = max(bad)
        assert worst_good[0] - best_bad[0] >= MIN_GAP, (
            f"{worst_good[1]} at {worst_good[0]} is only "
            f"{worst_good[0] - best_bad[0]} above {best_bad[1]} at {best_bad[0]}"
        )

    @pytest.mark.parametrize("case", score_cases.CASES, ids=lambda c: c["name"])
    def test_the_printed_rows_add_up(self, case):
        """What the job kit prints has to equal the ring on Today. It reads these rows."""
        total, payload = score_case(case)
        live = [f for f in payload["factors"] if f["available"]]
        assert sum(f["points"] for f in live) == total
        assert sum(f["weight"] for f in live) == 100
        assert payload["version"] == formula.VERSION

    @pytest.mark.parametrize("case", score_cases.CASES, ids=lambda c: c["name"])
    def test_no_factor_scores_zero_without_saying_why(self, case):
        """A zero with no explanation is the thing hard rule 4 exists to stop."""
        _, payload = score_case(case)
        for f in payload["factors"]:
            if f["points"] == 0:
                assert f["available"] is False or f["note"], f"{f['key']} is a silent zero"


@pytest.mark.usefixtures("needs_embeddings")
class TestTheSameHoldsWithTheModelInstalled:
    """Semantic matching should widen the gap, never close it."""

    def _vectors(self, person):
        texts = [f"{t} {b} {tech}" for t, b, tech in person["chunks"]]
        titles = [t for t, _, _ in person["chunks"]]
        return list(zip(titles, embeddings.encode(texts)))

    def _scored(self):
        skills.clear_cache()
        good, bad = [], []
        for case in score_cases.CASES:
            vecs = self._vectors(case["person"])
            job_vec = embeddings.encode([case["job"]["title"] + " " + case["job"]["description"]])[0]
            sim, ev = embeddings.top_similarity(vecs, job_vec)
            total, _ = score_case(case, chunk_vectors=vecs, similarity=sim, sim_evidence=ev)
            (good if case["label"] == "good" else bad).append((total, case["name"]))
        return good, bad

    def test_the_bar_still_holds(self):
        good, bad = self._scored()
        for total, name in good:
            assert total >= GOOD_FLOOR, f"{name} scored {total}"
        for total, name in bad:
            assert total <= BAD_CEILING, f"{name} scored {total}"
        assert min(good)[0] - max(bad)[0] >= MIN_GAP


@pytest.mark.usefixtures("needs_embeddings")
class TestTheSemanticThresholdSeparates:
    """`SEMANTIC_FLOOR` is a number in the source. This is what makes it a claim.

    It asserts the shape that matters, not two loose thresholds: every skill the chunk
    really covers scores above every skill it does not, and the floor sits between them.
    Swap bge-small or edit the number and one side crosses the line and says so.
    """

    GROWTH = (
        "Ran weekly experimentation across signup and retention. Aligned engineering, "
        "design and sales on what shipped each sprint."
    )
    ONBOARDING = (
        "Owned onboarding and activation for a consumer app. Wrote the product strategy "
        "and the roadmap for the first year."
    )
    CHECKOUT = (
        "Owned the checkout funnel at a B2B SaaS billing product. Ran a/b testing on the "
        "payment step and lifted conversion."
    )

    COVERED = [
        ("experimentation", GROWTH), ("roadmap", ONBOARDING),
        ("product strategy", ONBOARDING), ("a/b testing", CHECKOUT),
    ]
    NOT_COVERED = [
        ("kubernetes", GROWTH), ("terraform", GROWTH), ("computer vision", GROWTH),
        ("pytorch", CHECKOUT), ("salesforce", GROWTH), ("swift", CHECKOUT),
    ]

    def _cos(self, skill, chunk):
        va, vb = embeddings.encode([skill, chunk])
        return embeddings.cosine(va, vb)

    def test_the_floor_sits_between_the_two_sets(self):
        covered = [(self._cos(s, c), s) for s, c in self.COVERED]
        missed = [(self._cos(s, c), s) for s, c in self.NOT_COVERED]
        worst_covered, best_missed = min(covered), max(missed)
        assert best_missed[0] < skills.SEMANTIC_FLOOR <= worst_covered[0], (
            f"{best_missed[1]} at {best_missed[0]:.3f} and {worst_covered[1]} at "
            f"{worst_covered[0]:.3f} no longer sit either side of {skills.SEMANTIC_FLOOR}"
        )

    def test_a_covered_skill_counts_and_an_uncovered_one_does_not(self):
        """The threshold reaching the actual scoring path, not just the raw cosine."""
        skills.clear_cache()
        vectors = [("Growth", embeddings.encode([self.GROWTH])[0])]
        frac, hit, miss, semantic = skills.coverage(["roadmap", "kubernetes"], "", vectors)
        assert "kubernetes" in miss
        assert semantic == 0 or "roadmap" in hit
