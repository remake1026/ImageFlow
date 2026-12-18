"""轻量 JSON 预设存储。"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from app.qt.QtCore import QStandardPaths
from app.data_paths import configured_data_directory


def _path() -> Path:
    root = configured_data_directory() or Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation))
    root.mkdir(parents=True, exist_ok=True)
    return root / "presets.json"


def load_presets() -> dict[str, Any]:
    try:
        data = json.loads(_path().read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            return data
    except (OSError, UnicodeError, json.JSONDecodeError):
        pass
    return {"watermarks": {}, "naming": {}, "last_output": ""}


def save_presets(data: dict[str, Any]) -> None:
    # 写入中断或磁盘已满时，保留上一次可用的预设和任务。
    path = _path()
    content = json.dumps(data, ensure_ascii=False, indent=2)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
    try:
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
