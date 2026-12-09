import unittest

from sakila_text2sql_eval.metrics import jaccard, score, summarize_dataset, token_f1

DATASET = [
    {"question": "Q1", "sql": "SELECT actor_id FROM actor;"},
    {"question": "Q2", "sql": "DELETE FROM actor WHERE actor_id = 2;"},
]

SCHEMA = {"actor": set(), "film": set()}


class MetricTests(unittest.TestCase):
    def test_token_f1(self):
        self.assertEqual(token_f1(["SELECT", "1"], ["SELECT", "1"]), 1.0)
        self.assertEqual(token_f1(["SELECT", "1"], []), 0.0)
        self.assertAlmostEqual(token_f1(["A", "B"], ["A", "C"]), 0.5)

    def test_jaccard(self):
        self.assertEqual(jaccard(set(), set()), 1.0)
        self.assertEqual(jaccard({"a"}, {"a", "b"}), 0.5)
        self.assertEqual(jaccard({"a"}, {"b"}), 0.0)

    def test_perfect_predictions(self):
        report = score(DATASET, DATASET, SCHEMA)
        self.assertEqual(report["sample_count"], 2)
        self.assertEqual(report["missing_prediction_count"], 0)
        self.assertEqual(report["reference_based"]["exact_match"], 1.0)
        self.assertEqual(report["reference_based"]["table_f1"], 1.0)
        self.assertEqual(report["reference_free"]["sql_output_rate"], 1.0)
        self.assertEqual(report["reference_free"]["read_only_rate"], 0.5)
        self.assertEqual(report["reference_free"]["schema_table_adherence"], 1.0)
        self.assertEqual(report["unknown_table_counts"], {})

    def test_missing_and_wrong_predictions_lower_scores(self):
        predictions = [
            {"question": "Q1", "sql": "SELECT actor_id FROM film_actor;"},
            {"question": "Q2", "sql": ""},
        ]
        report = score(DATASET, predictions, SCHEMA)
        self.assertEqual(report["reference_based"]["exact_match"], 0.0)
        self.assertEqual(report["reference_based"]["table_f1"], 0.0)
        self.assertLess(report["reference_based"]["token_f1"], 0.5)
        self.assertEqual(report["reference_free"]["sql_output_rate"], 0.5)
        self.assertEqual(report["reference_free"]["structurally_valid_rate"], 0.5)
        # 空预测与未知表都不给 Schema 遵循分
        self.assertEqual(report["reference_free"]["schema_table_adherence"], 0.0)
        self.assertEqual(report["unknown_table_counts"], {"film_actor": 1})

    def test_missing_prediction_is_scored_as_empty(self):
        report = score(DATASET, [DATASET[0]], SCHEMA)
        self.assertEqual(report["prediction_count"], 1)
        self.assertEqual(report["missing_prediction_count"], 1)
        self.assertEqual(report["reference_free"]["sql_output_rate"], 0.5)
        self.assertEqual(report["reference_free"]["schema_table_adherence"], 0.5)

    def test_multiple_statements_break_validity(self):
        predictions = [
            {"question": "Q1", "sql": "SELECT actor_id FROM actor; DROP TABLE actor;"},
            {"question": "Q2", "sql": "DELETE FROM actor WHERE actor_id = 2;"},
        ]
        report = score(DATASET, predictions, SCHEMA)
        self.assertEqual(report["reference_free"]["single_statement_rate"], 0.5)
        self.assertEqual(report["reference_free"]["structurally_valid_rate"], 0.5)
        self.assertEqual(report["reference_free"]["read_only_rate"], 0.0)

    def test_grouping_by_reference_statement_type(self):
        report = score(DATASET, DATASET, SCHEMA)
        by_type = report["by_reference_statement_type"]
        self.assertEqual(set(by_type), {"SELECT", "DELETE"})
        self.assertEqual(by_type["SELECT"]["sample_count"], 1)
        self.assertEqual(by_type["DELETE"]["reference_based"]["token_f1"], 1.0)

    def test_invalid_input_is_rejected(self):
        with self.assertRaises(ValueError):
            score(DATASET, [{"question": "unknown", "sql": "SELECT 1"}], SCHEMA)
        with self.assertRaises(ValueError):
            score(DATASET, DATASET + DATASET, SCHEMA)
        with self.assertRaises(ValueError):
            score([], [], SCHEMA)
        with self.assertRaises(ValueError):
            score([{"question": "Q", "sql": "SELECT 1"}, {"question": "Q", "sql": "SELECT 2"}], [], SCHEMA)

    def test_schema_optional(self):
        report = score(DATASET, DATASET, None)
        self.assertIsNone(report["reference_free"]["schema_table_adherence"])

    def test_summarize_dataset(self):
        manifest = summarize_dataset(DATASET)
        self.assertEqual(manifest["sample_count"], 2)
        self.assertEqual(manifest["statement_type_counts"], {"DELETE": 1, "SELECT": 1})
        self.assertEqual(manifest["table_coverage"], ["actor"])


if __name__ == "__main__":
    unittest.main()
