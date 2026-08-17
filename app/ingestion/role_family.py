"""Role-family classification. Deterministic, never asks a model (BUILD_PLAN section 4).

Written from scratch from the demo's stated behaviour: the profile screen ships
"software · ai-ml · data · devops · product", and the queue mixes dev and product in
ONE ranked list (OPEN_DECISIONS C), so the family is a label, never a lane.

Two decisions this file exists to hold:

**The TITLE decides, not the description.** A first cut fell back to the job ad when the
title was unclear, and every tech company's ad says "engineer" somewhere, so a copywriter,
a Deal Desk Analyst and a Business Development Representative all landed in a queue asked
for as product plus software. A role is what it is called.

**Non-target families are named too.** Sales, marketing, finance, people, legal, support
and operations are classified rather than left unknown, so the filtered drawer can say
"sales role, and your chip asks for product + software" instead of the far less useful
"could not tell what kind of role this is".

**A family you cannot ask for is a profession the app cannot serve.** Fourteen families are
classified here and `TARGET_FAMILIES` lists the ones somebody can hunt for. Content was in
the first group and not the second: a content strategist typing "content strategist roles in
Bengaluru" got no role chip at all, and a missing role chip switches the role filter off
completely, so they saw every job from every board rather than none. Anything still outside
`TARGET_FAMILIES`, sales and finance and people and the rest, has that same problem today.
"""
from __future__ import annotations

import re

FAMILIES: dict[str, list[str]] = {
    # --- the families a job seeker on this product asks for
    "product": [
        r"product manager", r"product owner", r"group pm\b", r"associate product manager",
        r"\bapm\b", r"product lead", r"head of product", r"director of product",
        r"product management", r"(?<!\w)pm(?!\w)", r"product analyst", r"product operations",
    ],
    # Program and project management is delivery work, not product work. Counting it as
    # product put a Program Manager ad at the top of a queue of Product Manager roles.
    # It is named so the rejection reads as a reason rather than a shrug.
    "program": [
        r"program manager", r"programme manager", r"technical program manager", r"\btpm\b",
        r"project manager", r"delivery manager", r"scrum master", r"program lead",
    ],
    "ai-ml": [
        r"machine learning", r"\bml\b engineer", r"ml engineer", r"deep learning", r"\bnlp\b",
        r"computer vision", r"data scientist", r"applied scientist", r"research engineer",
        r"research scientist", r"\bllm\b", r"gen ?ai", r"\bai\b engineer", r"ai engineer",
        r"agent engineer", r"inference", r"kernels",
    ],
    "data": [
        r"data engineer", r"analytics engineer", r"data analyst", r"business intelligence",
        r"\betl\b", r"data platform", r"data warehouse", r"analytics manager", r"bi developer",
    ],
    "devops": [
        r"devops", r"site reliability", r"\bsre\b", r"platform engineer", r"infrastructure engineer",
        r"cloud engineer", r"kubernetes", r"release engineer", r"build engineer", r"systems engineer",
    ],
    "design": [
        r"product designer", r"ux designer", r"ui designer", r"design lead", r"interaction designer",
        r"visual designer", r"design manager", r"\bux\b researcher", r"motion designer",
    ],
    "software": [
        r"software engineer", r"software development engineer", r"software dev engineer",
        r"backend", r"back end", r"frontend", r"front end", r"full ?stack", r"full-stack",
        r"\bsde\b", r"\bswe\b", r"developer(?! relations| advocate| marketing)",
        r"android engineer", r"ios engineer", r"mobile engineer", r"web engineer",
        r"member of technical staff", r"\bmts\b", r"engineering manager", r"tech lead",
        r"principal engineer", r"staff engineer", r"solution engineer", r"solutions engineer",
        r"integration engineer", r"performance engineer", r"security engineer", r"qa engineer",
        r"test engineer", r"automation engineer", r"growth engineer", r"forward deployed engineer",
        r"developer relations", r"developer advocate", r"programmer",
    ],
    # Content and brand work. A family of its own rather than a corner of marketing, because
    # a content strategist is not looking for demand generation roles and the other way round.
    #
    # Every pattern here is deliberately specific enough that it cannot also match
    # "marketing" below. `classify` returns nothing when two families match the description
    # window, so an overlap would turn "Content Strategist" into an unreadable role rather
    # than a content one. That is why "Content Marketing Manager" stays marketing: the noun
    # that pays is marketing, and matching both would be worse than picking one.
    "content": [
        r"content strateg", r"content manager", r"content lead", r"head of content",
        r"content design", r"content writer", r"content producer", r"copywriter", r"copy writer",
        r"content specialist", r"content associate", r"content executive", r"content editor",
        # `content developer` collides with software's `developer` in the DESCRIPTION path,
        # where two matching families mean "the ad did not say". That is the honest answer for
        # an ad that says both, and the title path still reads it as content because content
        # comes first in ORDER. Real listings use it, so it stays.
        r"content developer",
        r"brand strateg", r"brand manager", r"brand lead", r"head of brand", r"brand executive",
        r"social media manager", r"social media lead", r"social media specialist",
        r"social media executive", r"editorial", r"\beditor\b",
    ],
    # --- families this product does not hunt for, named so the rejection is useful
    "marketing": [
        # `brand ` used to live here and now belongs to content. Left as `brand marketing` so
        # "Brand Marketing Manager" is still marketing without also matching content.
        r"marketing", r"\bpmm\b", r"product marketing", r"brand marketing",
        r"seo\b", r"communications", r"demand generation",
        r"growth marketing", r"performance marketing", r"\bgtm\b", r"go.to.market",
    ],
    "sales": [
        r"sales", r"account executive", r"account manager", r"business development",
        r"\bbdr\b", r"\bsdr\b", r"pre.?sales", r"partnerships", r"revenue operations",
        r"customer success", r"deal desk", r"channel manager", r"inside sales",
    ],
    "finance": [
        r"finance", r"financial", r"accountant", r"accounting", r"controller", r"treasury",
        r"audit", r"taxation", r"payroll", r"fp&a", r"procurement",
    ],
    "people": [
        r"recruit", r"talent acquisition", r"talent researcher", r"human resources", r"\bhr\b",
        r"people operations", r"people partner", r"business partner", r"learning and development",
        r"compensation and benefits",
    ],
    "legal": [r"legal", r"counsel", r"compliance officer", r"paralegal", r"privacy officer"],
    "support": [
        r"customer support", r"technical support", r"support engineer", r"help ?desk",
        r"customer experience", r"community manager(?! *[-,] *developer)",
    ],
    "operations": [
        r"operations manager", r"operations associate", r"operations analyst", r"business operations",
        r"supply chain", r"logistics", r"warehouse", r"category manager", r"strategy manager",
        r"chief of staff", r"executive assistant", r"office manager",
    ],
}

# Order matters: the most specific family that matches wins. Marketing and sales come
# BEFORE product and software, so "Product Marketing Manager" is marketing rather than
# product, and "Sales Engineer" is sales rather than software.
ORDER = [
    # "content" sits before "marketing" so "Content Strategist" and "Brand Manager" are
    # content roles, and before "design" so "Content Designer" is one too.
    "content",
    "marketing", "sales", "people", "finance", "legal", "support", "operations",
    # "program" sits before "product" so "Technical Program Manager" is program work,
    # not a product role.
    "program",
    "product", "ai-ml", "data", "devops", "design", "software",
]

# The families somebody can ask for. Everything else in FAMILIES exists so a rejection can
# name what the role actually was.
#
# `web/js/screens/onboarding.js` shows this same list as buttons on the profile step.
# `tests/test_role_family.py` asserts the two agree, because a family you can classify but
# cannot pick is a family nobody can hunt for.
TARGET_FAMILIES = frozenset({"product", "ai-ml", "data", "devops", "design", "software", "content"})

_COMPILED = {fam: [re.compile(p, re.I) for p in pats] for fam, pats in FAMILIES.items()}


# Where an ad names its own role: the opening, and any sentence that introduces it.
# Deliberately not the whole posting, which is the mistake the docstring above records.
_OPENING = 600
_NAMING = re.compile(
    r"(?:looking for|hiring|seeking|searching for|join us as|the role of|as an?|you will be)"
    r"[^.\n]{0,120}",
    re.I,
)


def _naming_window(description: str) -> str:
    d = description or ""
    return " ".join([d[:_OPENING]] + _NAMING.findall(d[:6000])[:6])


def classify(title: str, description: str = "") -> str | None:
    """The title decides. The ad is read only when the title says nothing at all.

    The fallback is narrow on purpose. A first cut read the whole posting, and every tech
    company's ad says "engineer" somewhere, so a copywriter and a Deal Desk Analyst landed
    in a queue asked for as product plus software. So: only the opening and the sentences
    that introduce the role, and only when exactly ONE family matches there. Two families
    in the window means the ad did not say either, and unknown stays unknown.
    """
    t = title or ""
    if t.strip():
        for fam in ORDER:
            if any(rx.search(t) for rx in _COMPILED[fam]):
                return fam

    window = _naming_window(description)
    if not window.strip():
        return None
    hits = [fam for fam in ORDER if any(rx.search(window) for rx in _COMPILED[fam])]
    return hits[0] if len(hits) == 1 else None


def families_in_sentence(text: str) -> list[str]:
    """What the goal sentence asked for. 'product and dev roles' -> product, software."""
    t = (text or "").lower()
    found: list[str] = []
    aliases = {
        "product": [r"\bproduct\b", r"\bpm\b", r"\bpms\b"],
        "software": [r"\bdev\b", r"\bdevs\b", r"developer", r"engineering", r"engineer",
                     r"software", r"\bsde\b", r"backend", r"frontend", r"full ?stack"],
        "ai-ml": [r"\bai\b", r"\bml\b", r"machine learning", r"data scientist", r"\bllm\b"],
        "data": [r"data engineer", r"analytics", r"data analyst"],
        "devops": [r"devops", r"\bsre\b", r"\binfra\b", r"infrastructure", r"platform"],
        "design": [r"\bdesign\b", r"designer", r"\bux\b"],
        # Without these, "content strategist roles in Bengaluru" produced no role chip at
        # all, and a missing role chip switches the role filter off completely: the person
        # got every job from every board instead of no jobs.
        "content": [r"\bcontent\b", r"\bbrand\b", r"copywrit", r"social media", r"editorial",
                    r"\beditor\b"],
    }
    for fam, pats in aliases.items():
        if any(re.search(p, t) for p in pats):
            found.append(fam)
    return found
