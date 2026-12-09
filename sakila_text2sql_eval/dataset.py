"""数据集与 DDL Schema 加载。"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DATASET = DEFAULT_DATA_DIR / "q2sql_pairs.json"
DEFAULT_DDL = DEFAULT_DATA_DIR / "ddl_statements.yaml"

DDL_TABLE_RE = re.compile(
    r"^([A-Za-z_][\w$]*):\s*[\"']?CREATE\b",
    re.MULTILINE | re.IGNORECASE,
)


def load_records(path: Path | str) -> list[dict[str, Any]]:
    """读取 JSON 数组或 JSONL 文件。"""
    path = Path(path)
    content = path.read_text(encoding="utf-8-sig")
    try:
        records = json.loads(content)
    except json.JSONDecodeError:
        records = [json.loads(line) for line in content.splitlines() if line.strip()]
    if not isinstance(records, list):
        raise ValueError(f"{path} must contain a JSON array or JSONL records")
    if not all(isinstance(row, dict) for row in records):
        raise ValueError(f"{path} must contain JSON objects")
    return records


def load_schema(path: Path | str = DEFAULT_DDL) -> dict[str, set[str]]:
    """从 DDL YAML 提取 Sakila 合法表名（值先留空，仅用于表名校验）。"""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"DDL file not found: {path}")
    tables = DDL_TABLE_RE.findall(path.read_text(encoding="utf-8"))
    if not tables:
        raise ValueError(f"No table definitions found in {path}")
    return {table.lower(): set() for table in tables}


def write_json(payload: Any, path: Path | str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def write_text(content: str, path: Path | str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
