# Sakila Text2SQL 评估体系

面向 [Sakila](https://dev.mysql.com/doc/sakila/en/) 数据库 Text2SQL 任务的**可复现、零第三方依赖**评估工程。
输入「问题 + 预测 SQL」，输出有参照 / 无参照两类指标，并生成 JSON 与 Markdown 报告。

核心约束：**评估过程不执行任何生成的 SQL**。Sakila 参考集中含 `INSERT`、`UPDATE`、`DELETE`，
执行式评估会改动数据库，因此这里改用语料级与结构级指标。

---

## 目录结构

```text
rag-project04-sakila-text2sql-eval/
├─ evaluate.py                      # 脚本入口（等价于 python -m sakila_text2sql_eval）
├─ sakila_text2sql_eval/
│  ├─ normalize.py                  # SQL 分词、归一化、语句类型、表引用、子句特征
│  ├─ metrics.py                    # token/table/clause F1、Jaccard、评分汇总
│  ├─ dataset.py                    # 数据集与 DDL Schema 加载、报告写盘
│  ├─ report.py                     # Markdown 报告渲染
│  └─ cli.py                        # 命令行参数与 --generate 接入
├─ data/
│  ├─ q2sql_pairs.json              # 36 条参考 问题-SQL 对（9 SELECT / 9 INSERT / 9 UPDATE / 9 DELETE）
│  ├─ ddl_statements.yaml           # Sakila DDL，用于表名校验
│  └─ db_description.yaml           # 表/字段中文说明，供生成器构造 Prompt
├─ samples/predictions_demo.json    # 手工构造的示例预测（含典型错误，仅用于演示报告）
├─ reports/                         # 生成的评估报告
└─ tests/                           # 23 个 unittest 用例
```

## 快速开始

无需安装依赖，Python 3.10+ 即可。

```powershell
# 1. 看数据集画像（题量、语句类型分布、覆盖表）
python evaluate.py --describe

# 2. 评估已有预测，同时导出 JSON 和 Markdown
python evaluate.py --predictions samples\predictions_demo.json `
  --json-out reports\demo_report.json `
  --markdown-out reports\demo_report.md

# 3. 跑单元测试
python -m unittest discover -s tests -v
```

预测文件支持 JSON 数组或 JSONL，每条记录需含 `question` 与 `sql`：

```json
[{"question": "List all actors with their IDs and names.", "sql": "SELECT actor_id, first_name, last_name FROM actor;"}]
```

## 指标

### 有参照（需要参考答案）

| 指标 | 定义 |
| --- | --- |
| `exact_match` | 归一化后词元序列完全一致：忽略关键字大小写、空白、注释、代码围栏、末尾分号；字符串字面量保留 |
| `token_f1` | 词元多重集的 Precision / Recall 调和平均，部分正确也能得分 |
| `table_f1` | 预测与参考引用表集合的 Jaccard，直接暴露「查错表」 |
| `clause_f1` | 结构特征集合的 Jaccard：`WHERE`、`JOIN`、`GROUP_BY`、`ORDER_BY`、聚合函数、`IS_NULL` 等 |

### 无参照（只看预测本身）

| 指标 | 定义 |
| --- | --- |
| `sql_output_rate` | 输出以 `SELECT`/`WITH`/`INSERT`/`UPDATE`/`DELETE` 开头的比例 |
| `structurally_valid_rate` | 单语句 + 括号平衡 + 受支持类型的比例（**轻量结构检查，非数据库语法校验**） |
| `single_statement_rate` | 单语句比例，用于抓「多语句拼接 / 注入式输出」 |
| `read_only_rate` | 被保守判定为只读 `SELECT` 的比例（出现 `INTO OUTFILE`、`FOR UPDATE` 等即不计数） |
| `schema_table_adherence` | 预测引用的表在 DDL 中存在的比例；空预测与未知表均计 0 |

报告还会给出：

- **按参考语句类型分组**的指标（SELECT / INSERT / UPDATE / DELETE 各自表现）
- **不在 DDL 中的表名**及出现次数，便于定位幻觉表
- **得分最低的 N 题**，含问题、参考 SQL、预测 SQL、预测表与未知表

`reports/demo_report.md` 是示例输出。

## 接入自己的 RAG 生成器

`--generate` 不内置模型调用，而是按路径加载一个外部模块，模块需实现：

```python
def generate_sql_for_question(question: str, exclude_question: str | None = None) -> str:
    ...
```

```powershell
python evaluate.py --generate --generator ..\rag-in-action\05-检索前处理-PreRetrieval\01-查询构建\Text2SQL\Sakila\05-text2sql-rag-v3-agent.py `
  --json-out reports\rag_v3_report.json --markdown-out reports\rag_v3_report.md
```

`exclude_question` 用于把当前题从 few-shot 检索结果里剔除，降低测试集泄漏。

## 关于执行准确率与测试集泄漏

1. **不做执行准确率**：参考集 36 题中 27 题是写操作，执行即改库；且执行准确率需要结果集比对逻辑与隔离库，
   本工程刻意保持「纯文本、可离线、可复现」。若要执行准确率，应在独立库上做，并只对 `SELECT` 子集计算。
2. **注意 few-shot 泄漏**：`data/q2sql_pairs.json` 常被 RAG 系统当作检索示例库。若同时用它当测试集，
   模型等于「见过答案」，分数会虚高。正式评估应准备独立的 held-out 题集，且不要把测试集写入向量库。

## 验证状态

当前环境已验证：

```text
python -m unittest discover -s tests   ->  Ran 23 tests, OK
python evaluate.py --describe          ->  36 题，SELECT/INSERT/UPDATE/DELETE 各 9
python evaluate.py --predictions samples\predictions_demo.json
  exact_match 0.6667 / token_f1 0.8857 / table_f1 0.8611 / clause_f1 0.9306
  sql_output_rate 0.9444 / structurally_valid_rate 0.9167 / schema_table_adherence 0.8611
```

示例预测是手工构造的「典型错误版」（错表名、漏 `WHERE`、空输出、多语句、`SELECT *`、代码围栏），
用于验证指标区分度与报告可读性，**不代表任何真实模型能力**。
