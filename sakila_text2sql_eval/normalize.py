"""SQL 归一化与轻量结构分析。

设计原则：只用标准库，不执行任何 SQL，也不做数据库级语法校验。
归一化结果用于打分，因此必须稳定、可解释。
"""

from __future__ import annotations

import re
from typing import Any

SQL_TOKEN_RE = re.compile(
    r"""--[^\r\n]*|/\*.*?\*/|"(?:\\.|""|[^"\\])*"|'(?:\\.|''|[^'\\])*'|"""
    r"""`(?:``|[^`])*`|[A-Za-z_][A-Za-z_0-9$]*|\d+(?:\.\d+)?|"""
    r"""<=|>=|<>|!=|[(),.;*+=<>/-]|\S""",
    re.DOTALL,
)
SQL_KEYWORDS = {
    "ALL", "AND", "AS", "ASC", "BETWEEN", "BY", "CASE", "DESC", "DISTINCT",
    "ELSE", "END", "FROM", "GROUP", "HAVING", "IN", "INSERT", "INTO", "IS",
    "JOIN", "LEFT", "LIKE", "LIMIT", "NOT", "NULL", "ON", "OR", "ORDER",
    "RIGHT", "SELECT", "SET", "THEN", "UNION", "UPDATE", "VALUES", "WHEN",
    "WHERE", "WITH", "OUTFILE", "DUMPFILE", "OFFSET", "CREATE", "TABLE",
}
STATEMENT_TYPES = {"SELECT", "WITH", "INSERT", "UPDATE", "DELETE"}
TABLE_INTRODUCERS = {"FROM", "JOIN", "UPDATE", "INTO"}
TABLE_PREFIXES = {"ONLY", "LOW_PRIORITY", "IGNORE", "DELAYED", "HIGH_PRIORITY"}
AGGREGATE_FUNCTIONS = {"COUNT", "SUM", "AVG", "MIN", "MAX"}
CLAUSE_KEYWORDS = {
    "WHERE", "LIMIT", "HAVING", "UNION", "DISTINCT", "JOIN", "LIKE",
    "BETWEEN", "CASE", "OFFSET", "VALUES", "SET", "INSERT", "UPDATE", "DELETE",
}
CLAUSE_PAIRS = {
    ("GROUP", "BY"): "GROUP_BY",
    ("ORDER", "BY"): "ORDER_BY",
    ("IS", "NULL"): "IS_NULL",
    ("IS", "NOT"): "IS_NOT",
    ("LEFT", "JOIN"): "LEFT_JOIN",
    ("RIGHT", "JOIN"): "RIGHT_JOIN",
    ("INNER", "JOIN"): "INNER_JOIN",
}
READ_ONLY_FORBIDDEN = {"INTO", "OUTFILE", "DUMPFILE", "UPDATE", "SHARE", "LOCK"}


def strip_code_fence(sql: str) -> str:
    """去掉模型常见的 ```sql 包裹。"""
    return re.sub(r"```(?:sql)?", "", sql, flags=re.IGNORECASE).strip()


def tokenize_sql(sql: str) -> list[str]:
    """把 SQL 切成归一化词元：关键字大写，字符串字面量原样保留。"""
    tokens: list[str] = []
    for token in SQL_TOKEN_RE.findall(strip_code_fence(sql)):
        if token.startswith("--") or token.startswith("/*"):
            continue
        tokens.append(token if token.startswith(("'", '"', "`")) else token.upper())
    if tokens and tokens[-1] == ";":
        tokens.pop()
    return tokens


def sql_shape(sql: str) -> dict[str, Any]:
    """判断语句类型与轻量结构属性。"""
    tokens = tokenize_sql(sql)
    statement_type = tokens[0] if tokens else ""
    semicolons = [index for index, token in enumerate(tokens) if token == ";"]
    single_statement = bool(tokens) and len(semicolons) <= 1 and (
        not semicolons or semicolons[0] == len(tokens) - 1
    )
    balanced = tokens.count("(") == tokens.count(")")
    supported = statement_type in STATEMENT_TYPES
    read_only = (
        statement_type == "SELECT"
        and single_statement
        and not READ_ONLY_FORBIDDEN & set(tokens)
    )
    return {
        "has_sql": supported,
        "statement_type": statement_type or "EMPTY",
        "single_statement": single_statement,
        "balanced": balanced,
        "structurally_valid": supported and single_statement and balanced,
        "read_only": read_only,
    }


def identifier(token: str) -> str:
    """去掉标识符的引号并统一小写，便于比较。"""
    return token.strip("`\"").lower()


def read_table_reference(tokens: list[str], start: int) -> tuple[str | None, int]:
    """从 `start` 起读取一个表名，支持 schema 前缀，返回 (表名, 下一个下标)。"""
    index = start
    while index < len(tokens) and tokens[index] in TABLE_PREFIXES:
        index += 1
    if index >= len(tokens) or tokens[index] in SQL_KEYWORDS or tokens[index] == "(":
        return None, start
    name = identifier(tokens[index])
    index += 1
    while index + 1 < len(tokens) and tokens[index] == ".":
        name = identifier(tokens[index + 1])
        index += 2
    return name, index


def referenced_tables(sql: str) -> set[str]:
    """抽取 SQL 引用的表名集合，覆盖 FROM / JOIN / 逗号连表 / UPDATE / INSERT INTO。"""
    tokens = tokenize_sql(sql)
    tables: set[str] = set()
    index = 0
    while index < len(tokens):
        if tokens[index] not in TABLE_INTRODUCERS:
            index += 1
            continue
        table, next_index = read_table_reference(tokens, index + 1)
        if table is None:
            index += 1
            continue
        tables.add(table)
        index = next_index
        if index < len(tokens) and tokens[index] == "AS":
            index += 2
        elif index < len(tokens) and tokens[index] not in SQL_KEYWORDS and tokens[index] not in {",", "(", ")"}:
            index += 1
        while index < len(tokens) and tokens[index] == ",":
            table, next_index = read_table_reference(tokens, index + 1)
            if table is None:
                break
            tables.add(table)
            index = next_index
    return tables


def clause_features(sql: str) -> set[str]:
    """抽取 SQL 的结构特征集合，用于 clause_f1。"""
    tokens = tokenize_sql(sql)
    features = {tokens[0]} if tokens else set()
    features.update(token for token in tokens if token in CLAUSE_KEYWORDS)
    features.update(token for token in tokens if token in AGGREGATE_FUNCTIONS)
    for left, right in zip(tokens, tokens[1:]):
        label = CLAUSE_PAIRS.get((left, right))
        if label:
            features.add(label)
    return features
