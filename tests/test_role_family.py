"""Content and brand roles, and the six families that were here before them.

The tool understood fourteen professions well enough to reject them and let you ask for six.
A content strategist typing "content strategist roles in Bengaluru" got no role chip at all,
and a missing role chip switches the role filter off completely: they saw every job from
every board instead of no jobs.
"""
from __future__ import annotations

import pathlib
import re

import pytest

from app.ingestion import role_family as rf
from app.services import preferences

ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestTheContentFamily:
    @pytest.mark.parametrize("title", [
        "Brand Strategist", "Content Strategist", "Brand Manager", "Social Media Manager",
    ])
    def test_the_four_roles_asked_for(self, title):
        assert rf.classify(title, "") == "content"

    @pytest.mark.parametrize("title", [
        "Content Manager", "Senior Content Designer", "Copywriter", "Copy Writer",
        "Content Writer", "Editor", "Editorial Lead", "Head of Brand", "Head of Content",
        "Brand Lead", "Social Media Lead", "Content Producer", "Senior Content Strategist",
    ])
    def test_its_obvious_siblings_come_with_it(self, title):
        assert rf.classify(title, "") == "content"

    def test_you_can_actually_ask_for_it(self):
        """Classifying a role and being able to hunt for it are different things. Marketing
        has always been classified and has never been askable."""
        assert "content" in rf.TARGET_FAMILIES
        assert "marketing" not in rf.TARGET_FAMILIES

    @pytest.mark.parametrize("sentence,expected", [
        ("content strategist remote", "content"),
        ("brand manager jobs in Bengaluru", "content"),
        ("social media manager Pune", "content"),
        ("copywriting roles, remote", "content"),
        ("editorial jobs in Mumbai", "content"),
    ])
    def test_a_content_person_now_gets_a_role_chip(self, sentence, expected):
        """The whole defect. No role chip means no role filter, and an unfiltered queue of
        3364 jobs is worse than an empty one."""
        chips = preferences.compile_sentence(sentence)
        role = next((c for c in chips if c["kind"] == "role"), None)
        assert role is not None, "no role chip means the role filter is switched off entirely"
        assert expected in role["value"]["families"]


class TestNothingElseMoved:
    @pytest.mark.parametrize("title,family", [
        # `brand ` used to be a marketing pattern and is now content's. These must not follow.
        ("Product Marketing Manager", "marketing"),
        ("Brand Marketing Manager", "marketing"),
        ("Growth Marketing Lead", "marketing"),
        ("Performance Marketing Manager", "marketing"),
        ("SEO Specialist", "marketing"),
        ("Demand Generation Manager", "marketing"),
        # Content sits before design in the order, so this pair proves the boundary.
        ("Product Designer", "design"),
        ("UX Designer", "design"),
        ("Product Manager", "product"),
        ("Technical Program Manager", "program"),
        ("Sales Engineer", "sales"),
        ("Software Engineer", "software"),
        ("Community Manager", "support"),
    ])
    def test_the_families_that_were_already_right(self, title, family):
        assert rf.classify(title, "") == family

    @pytest.mark.parametrize("sentence,expected", [
        ("product manager roles in Pune", ["product"]),
        ("software engineer jobs remote", ["software"]),
        ("data analyst in Bengaluru", ["data"]),
    ])
    def test_the_old_chips_are_unchanged(self, sentence, expected):
        chips = preferences.compile_sentence(sentence)
        role = next((c for c in chips if c["kind"] == "role"), None)
        assert role and role["value"]["families"] == expected


class TestTheDescriptionFallbackStillWorks:
    """`classify` reads the ad only when the title says nothing, and only when exactly ONE
    family matches there. Two matches means the ad did not say either. So a content pattern
    that also matched marketing would turn "Content Strategist" in an ad into an unreadable
    role rather than a content one, which is why they were moved out of marketing and not
    copied."""

    def test_no_content_pattern_also_matches_marketing(self):
        overlaps = []
        for pattern in rf.FAMILIES["content"]:
            rx = re.compile(pattern, re.I)
            for other in rf.FAMILIES["marketing"]:
                # A sample the content pattern is meant to catch.
                for sample in ("Content Strategist", "Brand Manager", "Social Media Manager",
                               "Copywriter", "Content Designer", "Editor"):
                    if rx.search(sample) and re.search(other, sample, re.I):
                        overlaps.append((pattern, other, sample))
        assert not overlaps, f"these would make classify() return None: {overlaps}"

    def test_an_ad_that_names_a_content_role_is_read(self):
        assert rf.classify("", "We are hiring a content strategist to own the blog.") == "content"

    def test_an_ad_naming_two_families_stays_unknown(self):
        assert rf.classify("", "Looking for a content strategist. Hiring a backend engineer too.") is None


class TestTheTwoFamilyListsAgree:
    def test_the_profile_picker_offers_every_askable_family(self):
        """The picker on the profile step has its own hardcoded list. A family you can
        classify but cannot pick is a family nobody can hunt for."""
        js = (ROOT / "web" / "js" / "screens" / "onboarding.js").read_text(encoding="utf-8")
        m = re.search(r"const FAMILIES = \[(.*?)\];", js, re.S)
        assert m, "the FAMILIES list moved or was renamed"
        in_js = {p.strip().strip("'\"") for p in m.group(1).split(",") if p.strip()}
        assert in_js == set(rf.TARGET_FAMILIES), (
            f"the picker and TARGET_FAMILIES disagree. only in the screen: {in_js - set(rf.TARGET_FAMILIES)}, "
            f"only in Python: {set(rf.TARGET_FAMILIES) - in_js}"
        )

    def test_every_askable_family_has_a_search_phrase(self):
        """The aggregators are asked for a phrase per family. A family with no phrase is one
        the aggregator boards never get asked about."""
        from app.services.hunt import FAMILY_WORDS

        missing = set(rf.TARGET_FAMILIES) - set(FAMILY_WORDS)
        assert not missing, f"no aggregator search phrase for: {missing}"

    def test_every_family_in_the_order_exists(self):
        assert set(rf.ORDER) == set(rf.FAMILIES)

    def test_content_is_ordered_before_marketing_and_design(self):
        assert rf.ORDER.index("content") < rf.ORDER.index("marketing")
        assert rf.ORDER.index("content") < rf.ORDER.index("design")
