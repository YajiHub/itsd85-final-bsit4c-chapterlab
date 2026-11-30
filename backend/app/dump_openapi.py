"""Dump the OpenAPI document: `python -m app.dump_openapi [openapi.json | path.yaml]`.

backend/openapi.json feeds the typed frontend client; docs/03-api/openapi.yaml is the API
reference (D3). CI regenerates both and fails if either differs from the committed copy.
"""

import json
import sys
from pathlib import Path

from app.main import app

out = Path(sys.argv[1] if len(sys.argv) > 1 else "openapi.json")
spec = app.openapi()
if out.suffix in (".yaml", ".yml"):
    import yaml

    text = yaml.safe_dump(spec, sort_keys=True, allow_unicode=True, width=100)
else:
    text = json.dumps(spec, indent=2, sort_keys=True) + "\n"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(text, encoding="utf-8", newline="\n")
print(f"wrote {out}")
