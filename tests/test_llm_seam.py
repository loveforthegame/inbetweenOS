"""The LLM seam. Every one of these came from a real reply the CLI backend produced.

The seam has to survive a model that answers in prose, in markdown, in a fence, or in
a schema it invented, because it does all four. What it must never do is turn a bad
reply into a silently empty result.
"""
from __future__ import annotations

import pytest

from app.ai import client


class TestExtractingJsonOutOfWhateverArrived:
    def test_plain_json(self):
        assert client._extract_json('{"bullets": ["a"]}') == {"bullets": ["a"]}

    def test_json_in_a_fence(self):
        assert client._extract_json('Here you go:\n```json\n{"bullets": ["a"]}\n```\nHope that helps.') \
            == {"bullets": ["a"]}

    def test_json_after_prose(self):
        text = 'JD was empty, so these are ordered by relevance.\n\n{"bullets": ["a", "b"]}'
        assert client._extract_json(text) == {"bullets": ["a", "b"]}

    def test_a_stray_brace_in_prose_does_not_win(self):
        """The real failure: "the set {} is empty" parsed first and returned nothing."""
        text = 'The set {} is empty, so here is the answer:\n{"bullets": ["a", "b", "c"]}'
        assert client._extract_json(text) == {"bullets": ["a", "b", "c"]}

    def test_braces_inside_strings_do_not_confuse_the_scan(self):
        text = 'note\n{"bullets": ["uses {curly} braces", "and \\"quotes\\""]}'
        assert client._extract_json(text)["bullets"][0] == "uses {curly} braces"

    def test_a_bare_array(self):
        assert client._extract_json('prose\n["a", "b"]') == ["a", "b"]

    def test_nothing_usable_raises(self):
        with pytest.raises(client.LLMUnavailable):
            client._extract_json("I am afraid I cannot help with that.")

    def test_an_empty_reply_raises(self):
        with pytest.raises(client.LLMUnavailable):
            client._extract_json("   ")


class TestAnEmptyAnswerIsAMissNotAnAnswer:
    def test_empty_object_retries_then_succeeds(self, monkeypatch):
        calls = []

        def fake(task, prompt, *, system="", max_tokens=2000, timeout=180, model=None):
            calls.append(prompt)
            return ("{}" if len(calls) == 1 else '{"bullets": ["a"]}'), "claude-opus-5"

        monkeypatch.setattr(client, "complete", fake)
        value, used = client.complete_json("generate_cv", "go")
        assert value == {"bullets": ["a"]}
        assert len(calls) == 2
        assert "first character of your reply must be" in calls[1]

    def test_prose_retries(self, monkeypatch):
        calls = []

        def fake(task, prompt, *, system="", max_tokens=2000, timeout=180, model=None):
            calls.append(prompt)
            return ("Sure, here are the bullets:" if len(calls) == 1 else '{"bullets": ["a"]}'), "m"

        monkeypatch.setattr(client, "complete", fake)
        assert client.complete_json("generate_cv", "go")[0] == {"bullets": ["a"]}
        assert len(calls) == 2

    def test_a_good_first_answer_does_not_retry(self, monkeypatch):
        calls = []

        def fake(task, prompt, *, system="", max_tokens=2000, timeout=180, model=None):
            calls.append(prompt)
            return '{"bullets": ["a"]}', "m"

        monkeypatch.setattr(client, "complete", fake)
        client.complete_json("generate_cv", "go")
        assert len(calls) == 1

    def test_the_json_instruction_reaches_the_user_message(self, monkeypatch):
        """The CLI backend runs inside another system prompt, which outranks an appended
        instruction. The guard has to be the last thing the model reads."""
        seen = {}

        def fake(task, prompt, *, system="", max_tokens=2000, timeout=180, model=None):
            seen["prompt"] = prompt
            seen["system"] = system
            return '{"ok": true}', "m"

        monkeypatch.setattr(client, "complete", fake)
        client.complete_json("parse_cv", "do the thing", system="you are a parser")
        assert client.GUARD in seen["prompt"]
        assert client.GUARD in seen["system"]


class TestNoBulletsIsAnErrorNotAnEmptyCv:
    def test_zero_bullets_raises(self, monkeypatch):
        from app.ai import generate_cv as ai_cv

        monkeypatch.setattr(ai_cv.client, "complete_json", lambda *a, **k: ({"bullets": []}, "m"))
        with pytest.raises(client.LLMUnavailable):
            ai_cv.write_bullets(job_title="PM", company="Razorpay", description="",
                                chunks=[{"id": 1, "title": "x", "body": "y", "tech": ""}])

    def test_an_empty_knowledge_base_is_refused_before_the_model_is_called(self):
        from app.ai import generate_cv as ai_cv

        with pytest.raises(ValueError):
            ai_cv.write_bullets(job_title="PM", company="Razorpay", description="", chunks=[])


class TestTheClassifierReadsWhateverKeyTheModelChose:
    """A plainly worded rejection came back as "unclear" because the model answered
    with {"category": "rejection"} and the code only read {"label": ...}. Saying
    "unclear" is a claim about the EMAIL, when the truth was about us."""

    @pytest.mark.parametrize("payload", [
        {"label": "rejection"},
        {"category": "rejection"},
        {"classification": "Rejection"},
        {"type": "rejected"},
        {"category": "decline"},
        "rejection",
    ])
    def test_a_rejection_is_read_as_a_rejection(self, payload, monkeypatch):
        from app.ai import classify as ai_classify

        monkeypatch.setattr(ai_classify.client, "complete_json", lambda *a, **k: (payload, "m"))
        assert ai_classify.classify("Unfortunately we are not moving forward.")["label"] == "rejection"

    @pytest.mark.parametrize("payload,expected", [
        ({"category": "interview_invite"}, "interview"),
        ({"category": "more information"}, "more_info"),
        ({"category": "offer_letter"}, "offer"),
        ({"category": "received"}, "acknowledgement"),
    ])
    def test_the_common_aliases_map_home(self, payload, expected, monkeypatch):
        from app.ai import classify as ai_classify

        monkeypatch.setattr(ai_classify.client, "complete_json", lambda *a, **k: (payload, "m"))
        assert ai_classify.classify("some email")["label"] == expected

    def test_an_unreadable_answer_falls_back_and_says_so(self, monkeypatch):
        from app.ai import classify as ai_classify

        monkeypatch.setattr(ai_classify.client, "complete_json",
                            lambda *a, **k: ({"thoughts": "hmm"}, "m"))
        got = ai_classify.classify("Unfortunately we have decided not to move forward.")
        assert got["label"] == "rejection", "the pattern reader answers when the model cannot"
        assert "pattern read" in got["how"]

    def test_a_genuinely_unclear_email_stays_unclear(self, monkeypatch):
        from app.ai import classify as ai_classify

        monkeypatch.setattr(ai_classify.client, "complete_json", lambda *a, **k: ({"label": "unclear"}, "m"))
        assert ai_classify.classify("Thanks!")["label"] == "unclear"
