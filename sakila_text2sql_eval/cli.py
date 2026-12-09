"""命令行入口：离线评分、生成预测、导出 JSON / Markdown 报告。"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from .dataset import DEFAULT_DATASET, DEFAULT_DDL, load_records, load_schema, write_json, write_text
from .metrics import score, summarize_dataset
from .report import render_markdown


def load_generator(path: Path):
    """按路径加载带 generate_sql_for_question 的生成器模块。"""
    if not path.exists():
        raise FileNotFoundError(f"Generator module not found: {path}")
    spec = importlib.util.spec_from_file_location("external_text2sql_generator", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load generator module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if not hasattr(module, "generate_sql_for_question"):
        raise AttributeError(
            f"{path} must expose generate_sql_for_question(question, exclude_question=None)"
        )
    return module


def generate_predictions(dataset: list[dict[str, Any]], generator_path: Path) -> list[dict[str, str]]:
    module = load_generator(generator_path)
    return [
        {
            "question": row["question"],
            "sql": module.generate_sql_for_question(row["question"], row["question"]),
        }
        for row in dataset
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sakila-text2sql-eval",
        description="评估 Sakila Text2SQL 结果：只读文本打分，不执行生成的 SQL。",
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--predictions", type=Path, help="预测文件（JSON 数组或 JSONL，含 question / sql）")
    source.add_argument("--generate", action="store_true", help="调用外部 RAG 生成器产出预测")
    source.add_argument("--describe", action="store_true", help="只输出数据集画像，不做评分")
    parser.add_argument("--generator", type=Path, help="--generate 使用的模块路径，需实现 generate_sql_for_question")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="参考数据集")
    parser.add_argument("--ddl", type=Path, default=DEFAULT_DDL, help="用于表名校验的 DDL YAML")
    parser.add_argument("--json-out", type=Path, help="导出完整 JSON 报告")
    parser.add_argument("--markdown-out", type=Path, help="导出 Markdown 报告")
    parser.add_argument("--top-errors", type=int, default=5, help="Markdown 中展示的低分样例数")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    dataset = load_records(args.dataset)

    if args.describe:
        print(json.dumps(summarize_dataset(dataset), ensure_ascii=False, indent=2))
        return 0

    if args.generate:
        if not args.generator:
            print("--generate 需要配合 --generator 指定实现 generate_sql_for_question 的模块", file=sys.stderr)
            return 2
        predictions = generate_predictions(dataset, args.generator)
    elif args.predictions:
        predictions = load_records(args.predictions)
    else:
        print("请指定 --predictions、--generate 或 --describe", file=sys.stderr)
        return 2

    report = score(dataset, predictions, load_schema(args.ddl))
    summary = {key: value for key, value in report.items() if key != "details"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if args.json_out:
        print(f"JSON 报告：{write_json(report, args.json_out)}")
    if args.markdown_out:
        markdown = render_markdown(report, top_n=args.top_errors, title=f"Sakila Text2SQL 评估报告（{args.dataset.name}）")
        print(f"Markdown 报告：{write_text(markdown, args.markdown_out)}")
    return 0
