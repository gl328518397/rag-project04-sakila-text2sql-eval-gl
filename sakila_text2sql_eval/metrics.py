"""有参照 / 无参照指标计算。

所有指标都基于 SQL 文本，不做数据库执行，因此可以安全地评估写类语句。
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from .normalize import (
    clause_features,
    referenced_tables,
    sql_shape,
    tokenize_sql,
)
from .dataset import load_records

REFERENCE_BASED_LABELS = {
    "exact_match": "归一化后完全匹配率",
    "token_f1": "词元级 F1",
    "table_f1": "引用表集合的 Jaccard",
    "clause_f1": "结构特征集合的 Jaccard",
}

REFERENCE_FREE_LABELS = {
    "sql_output_rate": "输出可识别 SQL 的比例",
    "structurally_valid_rate": "单语句 + 括号平衡的轻量结构合法率",
    "single_statement_rate": "单语句比例",
    "read_only_rate": "只读 SELECT 比例",
    "schema_table_adherence": "引用表存在于 DDL 的比例",
}


def token_f1(reference: list[str], prediction: list[str]) -> float:
    if not reference or not prediction:
        return 0.0
    overlap = sum((Counter(reference) & Counter(prediction)).values())
    if not overlap:
        return 0.0
    precision = overlap / len(prediction)
    recall = overlap / len(reference)
    return 2 * precision * recall / (precision + recall)


def jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    return len(left & right) / len(left | right)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _build_references(dataset: list[dict[str, str]]) -> dict[str, str]:
    references: dict[str, str] = {}
    for row in dataset:
        question, sql = row.get("question"), row.get("sql")
        if not isinstance(question, str) or not isinstance(sql, str):
            raise ValueError("Each reference row must contain string 'question' and 'sql' fields")
        if question in references:
            raise ValueError(f"Duplicate reference question: {question}")
        references[question] = sql
    if not references:
        raise ValueError("The reference dataset is empty")
    return references


def _build_predictions(
    predictions: list[dict[str, str]], references: dict[str, str]
) -> dict[str, str]:
    predicted: dict[str, str] = {}
    for row in predictions:
        question, sql = row.get("question"), row.get("sql")
        if not isinstance(question, str) or not isinstance(sql, str):
            raise ValueError("Each prediction row must contain string 'question' and 'sql' fields")
        if question in predicted:
            raise ValueError(f"Duplicate prediction question: {question}")
        if question not in references:
            raise ValueError(f"Prediction question is not in the reference dataset: {question}")
        predicted[question] = sql
    return predicted


def _score_one(
    question: str,
    reference_sql: str,
    prediction_sql: str,
    schema: dict[str, set[str]] | None,
) -> dict[str, Any]:
    reference_tokens = tokenize_sql(reference_sql)
    prediction_tokens = tokenize_sql(prediction_sql)
    shape = sql_shape(prediction_sql)
    reference_tables = referenced_tables(reference_sql)
    prediction_tables = referenced_tables(prediction_sql)
    if schema is None:
        schema_adherence = None
        unknown_tables: list[str] = []
    else:
        unknown_tables = sorted(prediction_tables - schema.keys())
        schema_adherence = (
            0.0
            if not prediction_tables
            else (len(prediction_tables) - len(unknown_tables)) / len(prediction_tables)
        )
    return {
        "question": question,
        "reference_sql": reference_sql,
        "predicted_sql": prediction_sql,
        "exact_match": bool(reference_tokens) and reference_tokens == prediction_tokens,
        "token_f1": token_f1(reference_tokens, prediction_tokens),
        "table_f1": jaccard(reference_tables, prediction_tables),
        "clause_f1": jaccard(clause_features(reference_sql), clause_features(prediction_sql)),
        "schema_adherence": schema_adherence,
        "reference_statement_type": sql_shape(reference_sql)["statement_type"],
        "reference_tables": sorted(reference_tables),
        "predicted_tables": sorted(prediction_tables),
        "unknown_tables": unknown_tables,
        **shape,
    }


def _summarize(details: list[dict[str, Any]], schema: dict[str, set[str]] | None) -> dict[str, Any]:
    count = len(details)
    return {
        "sample_count": count,
        "reference_based": {
            name: _mean([float(item[name]) for item in details])
            for name in REFERENCE_BASED_LABELS
        },
        "reference_free": {
            "sql_output_rate": _mean([float(item["has_sql"]) for item in details]),
            "structurally_valid_rate": _mean([float(item["structurally_valid"]) for item in details]),
            "single_statement_rate": _mean([float(item["single_statement"]) for item in details]),
            "read_only_rate": _mean([float(item["read_only"]) for item in details]),
            "schema_table_adherence": (
                _mean([float(item["schema_adherence"]) for item in details])
                if schema is not None
                else None
            ),
        },
    }


def score(
    dataset: list[dict[str, str]],
    predictions: list[dict[str, str]],
    schema: dict[str, set[str]] | None = None,
) -> dict[str, Any]:
    """计算完整评估报告（汇总 + 分类汇总 + 逐题明细）。"""
    references = _build_references(dataset)
    predicted = _build_predictions(predictions, references)

    details = [
        _score_one(question, reference_sql, predicted.get(question, ""), schema)
        for question, reference_sql in references.items()
    ]
    summary = _summarize(details, schema)
    summary["prediction_count"] = len(predicted)
    summary["missing_prediction_count"] = len(details) - len(predicted)

    by_type = {}
    for statement_type in sorted({item["reference_statement_type"] for item in details}):
        subset = [item for item in details if item["reference_statement_type"] == statement_type]
        by_type[statement_type] = _summarize(subset, schema)

    unknown_counter: Counter[str] = Counter()
    for item in details:
        unknown_counter.update(item["unknown_tables"])

    summary["by_reference_statement_type"] = by_type
    summary["unknown_table_counts"] = dict(unknown_counter.most_common())
    summary["details"] = details
    return summary


def summarize_dataset(dataset: list[dict[str, str]]) -> dict[str, Any]:
    """数据集画像：语句类型分布，便于说明评估集覆盖情况。"""
    references = _build_references(dataset)
    counter = Counter(sql_shape(sql)["statement_type"] for sql in references.values())
    return {
        "sample_count": len(references),
        "statement_type_counts": dict(sorted(counter.items())),
        "table_coverage": sorted({table for sql in references.values() for table in referenced_tables(sql)}),
    }


def load_dataset_manifest(path) -> dict[str, Any]:
    return summarize_dataset(load_records(path))
