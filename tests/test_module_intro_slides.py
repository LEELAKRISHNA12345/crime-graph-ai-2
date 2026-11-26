"""
Unit and Integration Tests for the 11 Professional Module Introduction Slides in CrimeGraph AI.
"""

import pytest
from ui.app import MODULE_INTRO_SLIDES, ABILITIES


def test_01_eleven_slides_count_and_alignment():
    """Verify exactly 11 module introduction slides exist and correspond to ABILITIES."""
    assert len(MODULE_INTRO_SLIDES) == 11, f"Expected 11 slides, found {len(MODULE_INTRO_SLIDES)}"
    assert len(ABILITIES) == 11, f"Expected 11 abilities, found {len(ABILITIES)}"

    for i in range(11):
        assert MODULE_INTRO_SLIDES[i]["num"] == f"SLIDE {i+1:02d}"
        assert MODULE_INTRO_SLIDES[i]["module_code"] == f"MOD-{i+1:02d}"
        assert MODULE_INTRO_SLIDES[i]["icon"] == ABILITIES[i]["icon"]


def test_02_all_required_sections_present_and_substantial():
    """Ensure every slide contains What It Does, How to Use, Realistic Example, and Expected Output."""
    narrative_keys = ["what_it_does", "how_to_use", "example", "output"]
    header_keys = ["title", "headline"]

    for slide in MODULE_INTRO_SLIDES:
        for k in header_keys:
            assert k in slide, f"Missing header '{k}' in {slide['num']}"
            assert isinstance(slide[k], str) and len(slide[k].strip()) >= 15, (
                f"Header '{k}' in {slide['num']} is too brief ({len(slide[k].strip())} chars)."
            )

        for k in narrative_keys:
            assert k in slide, f"Missing narrative '{k}' in {slide['num']}"
            assert isinstance(slide[k], str), f"Key '{k}' in {slide['num']} must be a string"
            assert len(slide[k].strip()) >= 50, (
                f"Narrative section '{k}' in {slide['num']} is too brief ({len(slide[k].strip())} chars). Expected substantial explanation."
            )


def test_03_zero_ai_prompts_and_zero_code():
    """Verify that all slides are free of AI prompts, code blocks, technical programming syntax, and prompt engineering."""
    forbidden_terms = [
        "prompt",
        "system prompt",
        "few-shot",
        "chain-of-thought",
        "instruction:",
        "def ",
        "return ",
        "import ",
        "function(",
        "select *",
        "insert into",
        "```",
        "class ",
        "console.log",
        "temperature=",
        "top_p=",
        "pydantic",
        "gemini-",
        "llm_model",
    ]

    for slide in MODULE_INTRO_SLIDES:
        for section in ["what_it_does", "how_to_use", "example", "output"]:
            content = slide[section].lower()
            for term in forbidden_terms:
                assert term not in content, (
                    f"Forbidden technical/prompt term '{term}' found in {slide['num']} section '{section}':\n{slide[section]}"
                )


def test_04_realistic_investigative_examples():
    """Ensure realistic criminal investigative scenarios are referenced across all slides."""
    investigative_keywords = [
        "burglary",
        "intrusion",
        "surveillance",
        "evidence",
        "fingerprint",
        "telemetry",
        "alibi",
        "detective",
        "investigator",
        "syndicate",
        "docket",
        "cctv",
        "suspect",
    ]

    for slide in MODULE_INTRO_SLIDES:
        ex = slide["example"].lower()
        has_investigative_context = any(kw in ex for kw in investigative_keywords)
        assert has_investigative_context, f"Slide {slide['num']} example lacks criminal investigative context: {slide['example']}"


def test_05_concrete_courtroom_deliverables():
    """Ensure every expected output defines concrete, legally admissible investigative deliverables."""
    output_keywords = [
        "dossier",
        "report",
        "record",
        "warrant",
        "matrix",
        "topology",
        "briefing",
        "certificate",
        "alerts",
        "compliance",
    ]

    for slide in MODULE_INTRO_SLIDES:
        out = slide["output"].lower()
        has_deliverable = any(kw in out for kw in output_keywords)
        assert has_deliverable, f"Slide {slide['num']} output lacks tangible deliverable description: {slide['output']}"
