"""把评估结果渲染成 Markdown 报告。"""

from __future__ import annotations

from typing import Any

from .metrics import REFERENCE_BASED_LABELS, REFERENCE_FREE_LABELS


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "✅" if value else "❌"
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join([" --- "] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(_fmt(cell) for cell in row) + " |")
    return "\n".join(lines)


def _summary_rows(summary: dict[str, Any]) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for name, value in summary["reference_based"].items():
        rows.append(["有参照", f"`{name}`", value, REFERENCE_BASED_LABELS[name]])
    for name, value in summary["reference_free"].items():
        rows.append(["无参照", f"`{name}`", value, REFERENCE_FREE_LABELS[name]])
    return rows


def _low_score_samples(details: list[dict[str, Any]], top_n: int) -> list[dict[str, Any]]:
    ranked = sorted(
        details,
        key=lambda item: (item["token_f1"], item["table_f1"], item["clause_f1"]),
    )
    return ranked[: max(0, top_n)]


def render_markdown(report: dict[str, Any], top_n: int = 5, title: str = "Sakila Text2SQL 评估报告") -> str:
    details = report["details"]
    lines = [
        f"# {title}",
        "",
        f"- 题目数：**{report['sample_count']}**",
        f"- 预测数：**{report['prediction_count']}**（缺失 {report['missing_prediction_count']}）",
        "",
        "## 总体指标",
        "",
        _table(["类别", "指标", "取值", "说明"], _summary_rows(report)),
        "",
        "## 按参考语句类型分组",
        "",
    ]

    by_type = report.get("by_reference_statement_type", {})
    header = ["参考类型", "题量", "exact_match", "token_f1", "table_f1", "clause_f1", "只读率", "Schema 遵循"]
    rows = [
        [
            statement_type,
            grouped["sample_count"],
            grouped["reference_based"]["exact_match"],
            grouped["reference_based"]["token_f1"],
            grouped["reference_based"]["table_f1"],
            grouped["reference_based"]["clause_f1"],
            grouped["reference_free"]["read_only_rate"],
            grouped["reference_free"]["schema_table_adherence"],
        ]
        for statement_type, grouped in by_type.items()
    ]
    lines.append(_table(header, rows))

    unknown = report.get("unknown_table_counts") or {}
    if unknown:
        lines.extend(["", "## 不在 DDL 中的表名", ""])
        lines.append(_table(["表名", "出现次数"], [[name, count] for name, count in unknown.items()]))

    samples = _low_score_samples(details, top_n)
    if samples:
        lines.extend(["", f"## 得分最低的 {len(samples)} 题", ""])
        for index, item in enumerate(samples, start=1):
            lines.extend([
                f"### {index}. token_f1 = {_fmt(item['token_f1'])}",
                "",
                f"- 问题：{item['question']}",
                f"- 参考 SQL：`{item['reference_sql']}`",
                f"- 预测 SQL：`{item['predicted_sql']}`",
                f"- 预测表：{item['predicted_tables'] or '无'}；未知表：{item['unknown_tables'] or '无'}",
                "",
            ])
    return "\n".join(lines).rstrip() + "\n"
