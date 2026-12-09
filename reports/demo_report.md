# Sakila Text2SQL 评估报告（q2sql_pairs.json）

- 题目数：**36**
- 预测数：**36**（缺失 0）

## 总体指标

| 类别 | 指标 | 取值 | 说明 |
| --- | --- | --- | --- |
| 有参照 | `exact_match` | 0.6667 | 归一化后完全匹配率 |
| 有参照 | `token_f1` | 0.8857 | 词元级 F1 |
| 有参照 | `table_f1` | 0.8611 | 引用表集合的 Jaccard |
| 有参照 | `clause_f1` | 0.9306 | 结构特征集合的 Jaccard |
| 无参照 | `sql_output_rate` | 0.9444 | 输出可识别 SQL 的比例 |
| 无参照 | `structurally_valid_rate` | 0.9167 | 单语句 + 括号平衡的轻量结构合法率 |
| 无参照 | `single_statement_rate` | 0.9167 | 单语句比例 |
| 无参照 | `read_only_rate` | 0.2500 | 只读 SELECT 比例 |
| 无参照 | `schema_table_adherence` | 0.8611 | 引用表存在于 DDL 的比例 |

## 按参考语句类型分组

| 参考类型 | 题量 | exact_match | token_f1 | table_f1 | clause_f1 | 只读率 | Schema 遵循 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DELETE | 9 | 0.5556 | 0.7175 | 0.6667 | 0.7222 | 0.0000 | 0.6667 |
| INSERT | 9 | 0.8889 | 0.9689 | 1.0000 | 1.0000 | 0.0000 | 1.0000 |
| SELECT | 9 | 0.5556 | 0.8933 | 0.7778 | 1.0000 | 1.0000 | 0.7778 |
| UPDATE | 9 | 0.6667 | 0.9633 | 1.0000 | 1.0000 | 0.0000 | 1.0000 |

## 不在 DDL 中的表名

| 表名 | 出现次数 |
| --- | --- |
| actors | 1 |
| categories | 1 |
| stores | 1 |

## 得分最低的 5 题

### 1. token_f1 = 0.0000

- 问题：Remove customer with ID 11.
- 参考 SQL：`DELETE FROM customer WHERE customer_id = 11;`
- 预测 SQL：``
- 预测表：无；未知表：无

### 2. token_f1 = 0.0000

- 问题：Delete inventory record with ID 21.
- 参考 SQL：`DELETE FROM inventory WHERE inventory_id = 21;`
- 预测 SQL：``
- 预测表：无；未知表：无

### 3. token_f1 = 0.5000

- 问题：Show all films and their descriptions.
- 参考 SQL：`SELECT film_id, title, description FROM film;`
- 预测 SQL：`SELECT * FROM film;`
- 预测表：['film']；未知表：无

### 4. token_f1 = 0.6000

- 问题：Delete the actor with ID 2.
- 参考 SQL：`DELETE FROM actor WHERE actor_id = 2;`
- 预测 SQL：`DELETE FROM actor;`
- 预测表：['actor']；未知表：无

### 5. token_f1 = 0.7200

- 问题：Create a new customer for store 1 named 'Alice Brown'.
- 参考 SQL：`INSERT INTO customer (store_id, first_name, last_name, create_date, address_id, active) VALUES (1, 'Alice', 'Brown', NOW(), 1, 1);`
- 预测 SQL：`INSERT INTO customer (store_id, first_name, last_name) VALUES (1, 'Alice', 'Brown');`
- 预测表：['customer']；未知表：无
