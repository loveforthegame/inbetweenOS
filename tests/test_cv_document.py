"""The generated CV is the person's own document, not a pile of bullets.

What it was before this: their name, a contact line, one heading, and six bullets. Their
employers, their dates, their education and their skills were all inside the file this app
had already read, and none of it reached the page. The bullets ran to three and four lines
because the only length limit lived in a prompt.
"""
from __future__ import annotations

import pytest

from app.services import cv_doc

CV_TEXT = """Shriti Nandini
shriti@example.com

SUMMARY
Brand and content lead with ten years across consumer and enterprise.

EXPERIENCE
Head of Brand, IGC
Jan 2021 to Mar 2024, Mumbai
Built the brand narrative, values and long term vision.
Wrote the corporate presentation now used for global pitches.

Content Lead, Clicebo
2019 to 2021
Took Clicebo from zero to a launch ready brand in the food category.

EDUCATION
Banasthali Vidyapith, BA English, 2012

SKILLS
Brand strategy, content design, editorial, campaign planning
"""

READ = {
    "sections": [
        {"name": "SUMMARY", "kind": "summary", "entries": [],
         "lines": ["Brand and content lead with ten years across consumer and enterprise."]},
        {"name": "EXPERIENCE", "kind": "experience", "lines": [], "entries": [
            {"org": "IGC", "role": "Head of Brand", "dates": "Jan 2021 to Mar 2024",
             "location": "Mumbai",
             "lines": ["Built the brand narrative, values and long term vision.",
                       "Wrote the corporate presentation now used for global pitches."]},
            {"org": "Clicebo", "role": "Content Lead", "dates": "2019 to 2021", "location": "",
             "lines": ["Took Clicebo from zero to a launch ready brand in the food category."]},
        ]},
        {"name": "EDUCATION", "kind": "education", "entries": [],
         "lines": ["Banasthali Vidyapith, BA English, 2012"]},
        {"name": "SKILLS", "kind": "skills", "entries": [],
         "lines": ["Brand strategy, content design, editorial, campaign planning"]},
    ]
}


class TestNothingReachesThePageThatIsNotInTheFile:
    def test_a_real_cv_survives_whole(self):
        out, dropped = cv_doc.verify(READ, CV_TEXT)
        assert dropped == 0
        assert [s["name"] for s in out["sections"]] == ["SUMMARY", "EXPERIENCE", "EDUCATION", "SKILLS"]
        assert len(cv_doc.experience(out)) == 2

    def test_a_section_the_file_never_had_is_dropped(self):
        read = {"sections": READ["sections"] + [
            {"name": "AWARDS", "kind": "other", "lines": ["Cannes Lion, 2023"], "entries": []}]}
        out, dropped = cv_doc.verify(read, CV_TEXT)
        assert dropped == 1
        assert "AWARDS" not in [s["name"] for s in out["sections"]]

    def test_an_invented_line_under_a_real_job_is_dropped(self):
        read = {"sections": [dict(READ["sections"][1])]}
        read["sections"][0] = {
            **read["sections"][0],
            "entries": [{**READ["sections"][1]["entries"][0],
                         "lines": ["Built the brand narrative, values and long term vision.",
                                   "Grew revenue by 30 percent in the first year."]}],
        }
        out, dropped = cv_doc.verify(read, CV_TEXT)
        kept = cv_doc.experience(out)[0]["lines"]
        assert dropped == 1
        assert all("revenue" not in l for l in kept)

    def test_an_invented_employer_takes_the_whole_entry_with_it(self):
        read = {"sections": [{"name": "EXPERIENCE", "kind": "experience", "lines": [], "entries": [
            {"org": "Google", "role": "Director of Brand", "dates": "2018", "location": "",
             "lines": []}]}]}
        out, dropped = cv_doc.verify(read, CV_TEXT)
        assert cv_doc.experience(out) == []
        assert dropped >= 1


class TestTheModelAnswersInItsOwnWords:
    """It was asked for name, kind and lines. The first real CV came back with heading,
    type, paragraph, labelled_list and grouped_list, and every section was thrown away."""

    def test_a_section_survives_whatever_the_keys_are_called(self):
        read = {"sections": [
            {"heading": "SUMMARY", "type": "paragraph",
             "content": "Brand and content lead with ten years across consumer and enterprise."},
        ]}
        out, dropped = cv_doc.verify(read, CV_TEXT)
        assert dropped == 0
        assert out["sections"][0]["name"] == "SUMMARY"
        assert out["sections"][0]["kind"] == "summary"
        assert out["sections"][0]["lines"]

    def test_a_section_full_of_jobs_is_experience_whatever_it_is_called(self):
        """Where a freelancer's work lives. Called "other" it would never be rewritten."""
        text = CV_TEXT.replace("EXPERIENCE", "SELECTED CLIENT ENGAGEMENTS")
        read = {"sections": [
            {"heading": "SELECTED CLIENT ENGAGEMENTS", "type": "engagements", "items": [
                {"client": "IGC", "work": ["Built the brand narrative, values and long term vision."]},
            ]},
        ]}
        out, _ = cv_doc.verify(read, text)
        assert out["sections"][0]["kind"] == "experience"
        assert cv_doc.experience(out)[0]["org"] == "IGC"

    def test_a_labelled_item_becomes_one_line(self):
        read = {"sections": [
            {"heading": "SKILLS", "items": [
                {"label": "Brand strategy", "detail": "content design, editorial, campaign planning"},
            ]},
        ]}
        out, dropped = cv_doc.verify(read, CV_TEXT)
        assert out["sections"][0]["lines"] == [
            "Brand strategy, content design, editorial, campaign planning"]
        assert dropped == 0

    def test_a_list_of_lines_is_never_glued_into_one(self):
        """Gluing them would carry an invented line into the file check on the back of a
        true one, which is the whole thing this file exists to stop."""
        read = {"sections": [
            {"heading": "EXPERIENCE", "roles": [
                {"company": "IGC", "title": "Head of Brand", "bullets": [
                    "Built the brand narrative, values and long term vision.",
                    "Grew revenue by 30 percent in the first year.",
                ]},
            ]},
        ]}
        out, dropped = cv_doc.verify(read, CV_TEXT)
        kept = cv_doc.experience(out)[0]["lines"]
        assert dropped == 1
        assert all("revenue" not in line for line in kept)


class TestNoModelIsStillACv:
    def test_the_file_is_split_by_its_own_headings(self):
        out = cv_doc.from_headings(CV_TEXT, ["SUMMARY", "EXPERIENCE", "EDUCATION", "SKILLS"])
        names = [s["name"] for s in out["sections"]]
        assert names == ["SUMMARY", "EXPERIENCE", "EDUCATION", "SKILLS"]
        edu = [s for s in out["sections"] if s["kind"] == "education"][0]
        assert "Banasthali" in edu["lines"][0]


class TestTheComposedPage:
    def test_each_line_sits_under_the_job_it_was_written_for(self):
        structure, _ = cv_doc.verify(READ, CV_TEXT)
        bullets = [
            {"text": "Built the brand for IGC", "entry": 0, "verified": True},
            {"text": "Launched Clicebo in food", "entry": 1, "verified": True},
        ]
        doc = cv_doc.compose(structure, bullets)
        exp = [s for s in doc if s["kind"] == "experience"][0]
        assert exp["entries"][0]["org"] == "IGC"
        assert exp["entries"][0]["bullets"][0]["text"] == "Built the brand for IGC"
        assert exp["entries"][1]["bullets"][0]["text"] == "Launched Clicebo in food"

    def test_education_and_skills_come_through_untouched(self):
        structure, _ = cv_doc.verify(READ, CV_TEXT)
        doc = cv_doc.compose(structure, [])
        edu = [s for s in doc if s["kind"] == "education"][0]
        assert edu["lines"] == ["Banasthali Vidyapith, BA English, 2012"]

    def test_steering_still_knows_which_line_it_is(self):
        structure, _ = cv_doc.verify(READ, CV_TEXT)
        bullets = [{"text": "a", "entry": 1}, {"text": "b", "entry": 0}]
        doc = cv_doc.compose(structure, bullets)
        exp = [s for s in doc if s["kind"] == "experience"][0]
        assert exp["entries"][0]["bullets"][0]["i"] == 1
        assert exp["entries"][1]["bullets"][0]["i"] == 0

    def test_a_cv_nobody_uploaded_still_renders(self):
        doc = cv_doc.compose({"sections": []}, [{"text": "Shipped a thing"}])
        assert doc[0]["kind"] == "experience"
        assert doc[0]["entries"][0]["bullets"][0]["text"] == "Shipped a thing"


class TestWritingPerEmployer:
    CHUNKS = [
        {"id": 1, "title": "IGC brand system", "body": "Built the brand narrative, values and "
         "long term vision for IGC, and wrote the corporate presentation.", "tech": "brand"},
        {"id": 2, "title": "Clicebo launch", "body": "Took Clicebo from zero to a launch ready "
         "brand in the food category.", "tech": "brand identity"},
    ]

    def _job(self):
        from app.db.models import Job

        return Job(user_id="u", title="Brand Lead", company_name="Zomato", description="brand work")

    def test_a_line_about_another_employer_never_prints_under_this_one(self, monkeypatch):
        from app.ai import generate_cv as ai_cv
        from app.services import generation

        monkeypatch.setattr(ai_cv, "write_entry_bullets", lambda **kw: {
            "bullets": ["Took Clicebo from zero to a launch ready brand in the food category."],
            "model": "m",
        } if kw["entry"]["org"] == "IGC" else {"bullets": [], "model": "m"})
        entries = cv_doc.experience(cv_doc.verify(READ, CV_TEXT)[0])
        accepted, rejected, model, errors = generation._tailor_entries(self._job(), entries, self.CHUNKS)
        wrong = [r for r in rejected if "not about your work at" in (r["reason"] or "")]
        assert wrong, "a Clicebo line under IGC has to be refused"
        assert "IGC" in wrong[0]["reason"]

    def test_a_long_line_is_cut_by_code_not_by_asking(self, monkeypatch):
        from app.ai import generate_cv as ai_cv
        from app.services import generation

        long_line = (
            "Built the brand narrative, values and long term vision for IGC, and wrote the "
            "corporate presentation now used for global pitches across every market the "
            "company sells into, while also running the editorial calendar and the campaign "
            "planning cycle end to end."
        )
        monkeypatch.setattr(ai_cv, "write_entry_bullets", lambda **kw: {"bullets": [long_line], "model": "m"})
        entries = cv_doc.experience(cv_doc.verify(READ, CV_TEXT)[0])
        accepted, rejected, model, errors = generation._tailor_entries(self._job(), entries, self.CHUNKS)
        for line in accepted:
            assert len(line["text"]) <= generation.MAX_BULLET_CHARS

    def test_a_cut_line_never_ends_on_a_dangling_word(self):
        """A real CV printed "and B2B companies, including a." because the cut fell
        mid-clause and a full stop was pasted on the end."""
        from app.services import generation

        long_line = (
            "Ran several client accounts at the same time as the only strategist, from "
            "first pitch through delivery and growth, for founder-led brands, startups, "
            "and B2B companies, including a household name in payments"
        )
        out = generation._trim_bullet(long_line)
        assert len(out) <= generation.MAX_BULLET_CHARS
        assert out.split()[-1].lower() not in generation._HANGING
        assert not out.endswith(".")

    def test_the_kept_lines_are_lines_not_labels(self):
        from app.services import generation

        entry = {"lines": ["Luxury", "Brand Narrative",
                           "Built the identity, narrative and tone of voice from scratch."]}
        assert generation._own_lines(entry) == [
            "Built the identity, narrative and tone of voice from scratch."]

    def test_a_job_the_rewrite_missed_keeps_their_own_words(self, monkeypatch):
        from app.ai import client
        from app.ai import generate_cv as ai_cv
        from app.services import generation

        def refuse(**kw):
            raise client.LLMUnavailable("no backend")

        monkeypatch.setattr(ai_cv, "write_entry_bullets", refuse)
        entries = cv_doc.experience(cv_doc.verify(READ, CV_TEXT)[0])
        accepted, rejected, model, errors = generation._tailor_entries(self._job(), entries, self.CHUNKS)
        assert errors
        assert accepted, "a CV must never come back emptier than the file it was built from"
        assert all(b["kind"] == "yours" for b in accepted)
        assert {b["entry"] for b in accepted} == {0, 1}


class TestThePageItself:
    def test_the_pdf_carries_the_whole_document(self, tmp_path):
        from app.services import pdf as pdf_svc

        structure, _ = cv_doc.verify(READ, CV_TEXT)
        doc = cv_doc.compose(structure, [
            {"text": "Built the brand narrative and the values for IGC", "entry": 0, "verified": True},
        ])
        path = pdf_svc.build(
            tmp_path / "cv.pdf",
            name="Shriti Nandini",
            email="shriti@example.com",
            college="Banasthali Vidyapith",
            role_line="Brand Lead",
            document=doc,
            template={"font_kind": "sans", "heading_ratio": 1.3, "bullet_style": "dot"},
        )
        text = pdf_svc.read_back(path)
        if not text:
            pytest.skip("pdfplumber is not installed, so the file cannot be read back")
        for expected in ("Shriti Nandini", "Head of Brand", "IGC", "Jan 2021",
                         "EDUCATION", "Banasthali", "SKILLS", "Built the brand narrative"):
            assert expected in text, f"{expected} did not reach the page"

    def test_the_headings_print_in_the_order_their_cv_had_them(self, tmp_path):
        from app.services import pdf as pdf_svc

        structure, _ = cv_doc.verify(READ, CV_TEXT)
        path = pdf_svc.build(
            tmp_path / "cv2.pdf", name="Shriti", email="", college="", role_line="",
            document=cv_doc.compose(structure, []),
            template=None,
        )
        text = pdf_svc.read_back(path)
        if not text:
            pytest.skip("pdfplumber is not installed, so the file cannot be read back")
        order = [text.index(h) for h in ("SUMMARY", "EXPERIENCE", "EDUCATION", "SKILLS")]
        assert order == sorted(order)

    def test_an_empty_section_prints_no_heading(self, tmp_path):
        from app.services import pdf as pdf_svc

        path = pdf_svc.build(
            tmp_path / "cv3.pdf", name="Shriti", email="", college="", role_line="",
            document=[{"name": "CERTIFICATIONS", "kind": "other", "lines": [], "entries": []}],
            template=None,
        )
        text = pdf_svc.read_back(path)
        if not text:
            pytest.skip("pdfplumber is not installed, so the file cannot be read back")
        assert "CERTIFICATIONS" not in text
