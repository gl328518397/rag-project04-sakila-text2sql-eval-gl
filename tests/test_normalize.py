import unittest

from sakila_text2sql_eval.normalize import (
    clause_features,
    referenced_tables,
    sql_shape,
    tokenize_sql,
)


class NormalizeTests(unittest.TestCase):
    def test_tokenize_ignores_formatting_and_keyword_case(self):
        reference = tokenize_sql("select actor_id from actor;")
        prediction = tokenize_sql("SELECT\n  actor_id\nFROM actor")
        self.assertEqual(reference, prediction)

    def test_tokenize_preserves_string_literal_values(self):
        self.assertNotEqual(
            tokenize_sql("SELECT * FROM actor WHERE first_name = 'JOHN'"),
            tokenize_sql("SELECT * FROM actor WHERE first_name = 'JANE'"),
        )

    def test_tokenize_strips_markdown_fence_and_comments(self):
        tokens = tokenize_sql("```sql\n-- comment\nSELECT 1;\n```")
        self.assertEqual(tokens, ["SELECT", "1"])

    def test_sql_shape_flags_multiple_statements_and_writes(self):
        multiple = sql_shape("SELECT 1; SELECT 2;")
        self.assertFalse(multiple["single_statement"])
        self.assertFalse(multiple["structurally_valid"])

        update = sql_shape("UPDATE actor SET first_name = 'A' WHERE actor_id = 1")
        self.assertEqual(update["statement_type"], "UPDATE")
        self.assertTrue(update["structurally_valid"])
        self.assertFalse(update["read_only"])

        select = sql_shape("SELECT * FROM actor")
        self.assertTrue(select["read_only"])

        into = sql_shape("SELECT * FROM actor INTO OUTFILE '/tmp/x'")
        self.assertFalse(into["read_only"])

        empty = sql_shape("   ")
        self.assertFalse(empty["has_sql"])
        self.assertFalse(empty["single_statement"])
        self.assertEqual(empty["statement_type"], "EMPTY")

    def test_sql_shape_detects_unbalanced_parentheses(self):
        self.assertFalse(sql_shape("SELECT COUNT(* FROM actor")["structurally_valid"])

    def test_referenced_tables_handles_joins_commas_and_writes(self):
        joined = referenced_tables(
            "SELECT * FROM actor a JOIN film_actor fa ON a.actor_id = fa.actor_id"
        )
        self.assertEqual(joined, {"actor", "film_actor"})

        comma = referenced_tables("SELECT * FROM actor a, film f WHERE a.actor_id = f.film_id")
        self.assertEqual(comma, {"actor", "film"})

        schema_prefixed = referenced_tables("SELECT * FROM sakila.actor AS a")
        self.assertEqual(schema_prefixed, {"actor"})

        write = referenced_tables("UPDATE actor SET first_name = 'A'")
        self.assertEqual(write, {"actor"})

        insert = referenced_tables("INSERT INTO actor (first_name) VALUES ('A')")
        self.assertEqual(insert, {"actor"})

        self.assertEqual(referenced_tables(""), set())

    def test_clause_features_distinguish_structure(self):
        base = clause_features("SELECT * FROM actor")
        grouped = clause_features("SELECT COUNT(*) FROM actor GROUP BY actor_id ORDER BY 1")
        self.assertIn("COUNT", grouped)
        self.assertIn("GROUP_BY", grouped)
        self.assertIn("ORDER_BY", grouped)
        self.assertNotEqual(base, grouped)


if __name__ == "__main__":
    unittest.main()
