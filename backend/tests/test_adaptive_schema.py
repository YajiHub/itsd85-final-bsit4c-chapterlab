import pytest
from pydantic import ValidationError

from app.schemas import LessonInput, PackInput, PackQuestion, Section

ROW3 = ["Scaling", "Vertical", "Horizontal"]


def section(**over):
    data = {
        "kind": "distinction",
        "heading": "SQL vs NoSQL",
        "columns": ["Aspect", "SQL", "NoSQL"],
        "rows": [ROW3, ["Model", "Tables", "Documents"]],
        "paragraphIds": [1, 2],
    }
    data.update(over)
    return data


def question(**over):
    data = {
        "prompt": "Which?",
        "choices": ["a", "b", "c", "d"],
        "correctChoice": 0,
        "explanation": "Because.",
        "paragraphId": 1,
        "quote": "x",
    }
    data.update(over)
    return data


def pack(**over):
    data = {
        "title": "P",
        "guide": [{"label": "L", "description": "D"}],
        "questions": [question() for _ in range(5)],
    }
    data.update(over)
    return data


def test_section_accepts_valid_table():
    s = Section.model_validate(section())
    assert s.kind == "distinction"
    assert s.model_dump(by_alias=True)["paragraphIds"] == [1, 2]


@pytest.mark.parametrize(
    "over",
    [
        {"columns": ["Only"], "rows": [["x"]]},
        {"columns": list("abcde"), "rows": [list("abcde")]},
        {"rows": []},
        {"rows": [ROW3] * 13},
        {"rows": [["a", "b"]]},
        {"rows": [["a", "b", "x" * 301]]},
        {"heading": "  "},
        {"kind": "essay"},
        {"rows": [["a", "b", "   "]]},
    ],
)
def test_section_rejects(over):
    with pytest.raises(ValidationError):
        Section.model_validate(section(**over))


def test_pack_input_section_count():
    with pytest.raises(ValidationError):
        PackInput.model_validate(pack(sections=[section()]))
    with pytest.raises(ValidationError):
        PackInput.model_validate(pack(sections=[section()] * 7))
    assert PackInput.model_validate(pack()).sections is None
    assert len(PackInput.model_validate(pack(sections=[section()] * 2)).sections) == 2


def test_question_kind_optional():
    assert PackQuestion.model_validate(question()).kind is None
    assert PackQuestion.model_validate(question(kind="scenario")).kind == "scenario"
    with pytest.raises(ValidationError):
        PackQuestion.model_validate(question(kind="essay"))


def test_lesson_input_style_default():
    assert LessonInput(title="T").study_style == "auto"
    assert LessonInput(title="T", study_style="case_based").study_style == "case_based"
    with pytest.raises(ValidationError):
        LessonInput(title="T", study_style="law")
