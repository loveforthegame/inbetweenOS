"""Is this skill covered by something the user has actually done?

The old answer was a literal substring search: "stakeholder management" had to appear word
for word in a chunk or it counted as a miss. Real knowledge bases say "aligned engineering,
design and sales every sprint", which is the same fact in a person's own words. Thirty of
the hundred points hung on that match, and it is most of why a good job scored 55.

Three tiers, first hit wins:

    literal   the words are there                          full credit
    alias     the words are there under another spelling   full credit
    semantic  the meaning is there, by the local model     partial credit

Deterministic throughout. The model that runs here is the local embedding model, which
returns a number, not a judgement. Nothing is asked to decide anything.
"""
from __future__ import annotations

import re
from typing import Any

from app.services import embeddings

# Below this, a skill and a chunk are not about the same thing. Measured, not chosen:
# against a real chunk, bge-small scores kafka 0.72, a/b testing 0.68, roadmap 0.65,
# experimentation 0.65 and product strategy 0.60, while kubernetes lands at 0.50,
# terraform 0.49, swift 0.50 and salesforce 0.55. 0.58 is the widest gap in that data.
#
# It is deliberately strict. A skill this misses still has two tiers above it, and a
# missed skill understates a score, while a false one puts a job in front of someone on a
# claim their CV cannot support. `TestTheSemanticThresholdSeparates` fails if a model
# change moves either side across the line.
#
# Known miss: "stakeholder management" against a chunk reading "aligned engineering,
# design and sales" scores 0.52. A person would call that covered. A small embedding
# model does not, and inventing a lower floor to catch it would let salesforce through.
SEMANTIC_FLOOR = 0.58

# ponytail: a flat discount. A 0.86 match and a 0.56 match both score 0.7, so the tier
# says "the meaning is there" and nothing finer. The ceiling is that a near-perfect
# semantic match never scores as well as a literal one. Upgrade path is to scale the
# credit with the cosine between the floor and 1.0.
SEMANTIC_CREDIT = 0.7

# Spellings, not synonyms. Every key is a string that appears in `enrich.SKILL_VOCAB`,
# which is a closed list of about ninety, so this table is bounded and reviewable. An
# alias means "these are the same words written differently". It never means "these are
# related ideas": that is what the semantic tier is for, at a lower credit.
SKILL_ALIASES: dict[str, list[str]] = {
    "postgres": ["postgresql", "psql"],
    "postgresql": ["postgres", "psql"],
    "node.js": ["nodejs", "node js", "node"],
    "next.js": ["nextjs", "next js"],
    "golang": ["go lang"],
    "c#": ["c sharp", "csharp", "dotnet", ".net"],
    "c++": ["cpp"],
    "scikit-learn": ["sklearn", "scikit learn"],
    "ci/cd": ["continuous integration", "continuous delivery", "github actions", "gitlab ci"],
    "rest api": ["restful", "rest apis", "http api"],
    "a/b testing": ["ab testing", "a b testing", "split testing", "experimentation"],
    "experimentation": ["a/b testing", "ab testing", "experiments"],
    "sql analytics": ["sql", "analytics sql"],
    "power bi": ["powerbi"],
    "react native": ["react-native"],
    "computer vision": ["cv models", "image recognition"],
    "nlp": ["natural language processing"],
    "llm": ["large language model", "large language models", "gpt", "language model"],
    "rag": ["retrieval augmented generation", "retrieval-augmented"],
    "go-to-market": ["gtm", "go to market"],
    "stakeholder management": ["stakeholder", "stakeholders", "cross-functional", "cross functional"],
    "product strategy": ["product vision", "strategy for the product"],
    "user research": ["user interviews", "customer research", "user testing"],
    "roadmap": ["roadmapping", "product roadmap"],
    "kyc": ["know your customer"],
    "upi": ["unified payments interface"],
    "microservices": ["micro services", "service oriented"],
    "kubernetes": ["k8s"],
    "elasticsearch": ["elastic search", "opensearch"],
    "mongodb": ["mongo"],
}

# One encode per distinct skill string, for the life of the process. The vocabulary is
# closed, so this saturates after the first hunt and later hunts encode nothing.
_SKILL_VEC: dict[str, list[float]] = {}


def clear_cache() -> None:
    _SKILL_VEC.clear()


def _literal(skill: str, hay: str) -> bool:
    pattern = re.escape(skill.lower()).replace(r"\ ", r"\s+")
    return bool(re.search(r"(?<![a-z0-9])" + pattern + r"(?![a-z0-9])", hay))


def _covered_by_words(skill: str, hay: str) -> bool:
    if _literal(skill, hay):
        return True
    return any(_literal(alias, hay) for alias in SKILL_ALIASES.get(skill.lower(), []))


def _skill_vectors(skills: list[str]) -> dict[str, list[float]]:
    """One batched encode for everything not already cached. Returns only what is known,
    so a model that will not load simply yields an empty dict."""
    missing = [s for s in skills if s not in _SKILL_VEC]
    if missing:
        try:
            for skill, vec in zip(missing, embeddings.encode(missing)):
                _SKILL_VEC[skill] = vec
        except embeddings.EmbeddingsUnavailable:
            return {s: _SKILL_VEC[s] for s in skills if s in _SKILL_VEC}
    return {s: _SKILL_VEC[s] for s in skills if s in _SKILL_VEC}


def coverage(
    skills: list[str],
    kb_text: str,
    chunk_vectors: list[tuple[str, list[float]]] | None = None,
) -> tuple[float, list[str], list[str], int]:
    """How much of this skill list the user's knowledge base covers.

    Returns (fraction 0-1, covered names, missing names, how many were semantic only).
    """
    if not skills:
        return (0.0, [], [], 0)
    hay = (kb_text or "").lower()
    vectors = chunk_vectors or []

    unmatched = [s for s in skills if not _covered_by_words(s, hay)]
    by_meaning: dict[str, bool] = {}
    if unmatched and vectors:
        skill_vecs = _skill_vectors([s.lower() for s in unmatched])
        for skill in unmatched:
            vec = skill_vecs.get(skill.lower())
            if not vec:
                continue
            best = max((embeddings.cosine(vec, cv) for _, cv in vectors), default=0.0)
            by_meaning[skill] = best >= SEMANTIC_FLOOR

    total = 0.0
    covered: list[str] = []
    missing: list[str] = []
    semantic = 0
    for skill in skills:
        if _covered_by_words(skill, hay):
            total += 1.0
            covered.append(skill)
        elif by_meaning.get(skill):
            total += SEMANTIC_CREDIT
            covered.append(skill)
            semantic += 1
        else:
            missing.append(skill)
    return (total / len(skills), covered, missing, semantic)


def points(
    required: list[str],
    preferred: list[str],
    kb_text: str,
    chunk_vectors: list[tuple[str, list[float]]] | None = None,
) -> dict[str, Any]:
    """The whole factor. Required carries three quarters of it, because a posting's
    must-haves and its nice-to-haves are not the same question."""
    if not required and not preferred:
        return {
            "fraction": 0.0,
            "available": False,
            "note": "the posting names no skills, so this cannot be scored",
            "evidence": [],
        }

    req_frac, req_hit, req_miss, req_sem = coverage(required, kb_text, chunk_vectors)
    pref_frac, pref_hit, _, pref_sem = coverage(preferred, kb_text, chunk_vectors)

    if required and preferred:
        fraction = 0.75 * req_frac + 0.25 * pref_frac
    else:
        fraction = req_frac if required else pref_frac

    semantic = req_sem + pref_sem
    named = len(required) + len(preferred)
    hit = len(req_hit) + len(pref_hit)
    note = f"{hit} of {named} named skills are in your chunks"
    if semantic:
        note += f", {semantic} of them by meaning rather than by wording"
    if not chunk_vectors:
        note += ". Near matches were not counted: the local model is not installed"
    if req_miss:
        note += f". Missing: {', '.join(req_miss[:4])}"
    return {
        "fraction": fraction,
        "available": True,
        "note": note,
        "evidence": req_hit + pref_hit,
    }
