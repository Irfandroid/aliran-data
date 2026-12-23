"""Write the dashboard payload consumed by the static pages site."""

from __future__ import annotations

import json
from pathlib import Path


def write_payload(payload: dict, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "aliran-data.json"
    js_path = output_dir / "aliran-data.js"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    js_path.write_text(
        "window.ALIRAN_DATA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    return json_path, js_path
