"""The committed API reference (docs/03-api/openapi.yaml) must match the served API."""

from pathlib import Path

import yaml

from app.main import app

REFERENCE = Path(__file__).resolve().parents[2] / "docs" / "03-api" / "openapi.yaml"


def test_committed_api_reference_matches_served_api():
    reference = yaml.safe_load(REFERENCE.read_text(encoding="utf-8"))
    assert reference == app.openapi(), (
        "run: uv run python -m app.dump_openapi ../docs/03-api/openapi.yaml"
    )


def test_every_operation_documents_role_and_errors():
    for path, ops in app.openapi()["paths"].items():
        for method, op in ops.items():
            assert op.get("x-required-role"), f"{method} {path}"
            assert op.get("summary"), f"{method} {path}"
            if op.get("parameters") or op.get("requestBody"):
                assert "400" in op["responses"], f"{method} {path}"


def test_quiz_payloads_hide_answer_keys():
    schemas = app.openapi()["components"]["schemas"]
    item = schemas["AttemptItemOut"]["properties"]
    assert "correctChoice" not in item and "explanation" not in item and "quote" not in item
