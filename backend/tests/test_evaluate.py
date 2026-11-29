import csv

from app.generation import evaluate
from app.generation.providers import StubProvider


def test_evaluate_records_styles_sections_and_kinds(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluate, "OUT", tmp_path)
    first = evaluate.excerpts()["A"]
    monkeypatch.setattr(evaluate, "excerpts", lambda: {"A": first})
    monkeypatch.setattr(evaluate, "_providers", lambda _which: [StubProvider()])
    monkeypatch.setattr(evaluate.time, "sleep", lambda _s: None)

    evaluate.main(1, "gemini", styles=["auto", "applied"], suffix="_adaptive")

    with (tmp_path / "generation_runs_adaptive.csv").open(encoding="utf-8") as f:
        runs = list(csv.DictReader(f))
    assert [r["run_id"] for r in runs] == ["A1-auto", "A1-applied"]
    assert [r["style"] for r in runs] == ["auto", "applied"]
    assert runs[0]["section_count"] == "3"
    assert runs[0]["section_kinds"] == "distinction;process;blueprint"
    assert runs[0]["kinds"] == "recall;recall;scenario;distinction;recall"

    with (tmp_path / "generation_items_adaptive.csv").open(encoding="utf-8") as f:
        items = list(csv.DictReader(f))
    assert len(items) == 10
    assert items[2]["kind"] == "scenario"
    assert items[0]["key"] in "ABCD" and items[0]["key_shuffled"] in "ABCD"
    assert not (tmp_path / "generation_runs.csv").exists()
