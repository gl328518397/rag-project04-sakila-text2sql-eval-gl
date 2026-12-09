import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from sakila_text2sql_eval.cli import main
from sakila_text2sql_eval.dataset import load_records, load_schema

DATASET = [
    {"question": "Q1", "sql": "SELECT actor_id FROM actor;"},
    {"question": "Q2", "sql": "DELETE FROM actor WHERE actor_id = 2;"},
]

DDL = '''
actor: "CREATE TABLE actor (actor_id INT);"
film: "CREATE TABLE film (film_id INT);"
'''


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.dataset = self.root / "dataset.json"
        self.ddl = self.root / "ddl.yaml"
        self.dataset.write_text(json.dumps(DATASET), encoding="utf-8")
        self.ddl.write_text(DDL, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(list(args))
        return code, buffer.getvalue()

    def test_scores_prediction_file_and_writes_reports(self):
        code, output = self.run_cli(
            "--predictions", str(self.dataset),
            "--dataset", str(self.dataset),
            "--ddl", str(self.ddl),
            "--json-out", str(self.root / "out" / "report.json"),
            "--markdown-out", str(self.root / "out" / "report.md"),
        )
        self.assertEqual(code, 0)
        self.assertIn('"exact_match": 1.0', output)
        self.assertTrue((self.root / "out" / "report.json").exists())
        markdown = (self.root / "out" / "report.md").read_text(encoding="utf-8")
        self.assertIn("# Sakila Text2SQL 评估报告", markdown)
        self.assertIn("token_f1", markdown)

    def test_describe_only_outputs_manifest(self):
        code, output = self.run_cli("--describe", "--dataset", str(self.dataset))
        self.assertEqual(code, 0)
        manifest = json.loads(output)
        self.assertEqual(manifest["statement_type_counts"], {"DELETE": 1, "SELECT": 1})

    def test_missing_source_returns_error(self):
        code, _ = self.run_cli("--dataset", str(self.dataset))
        self.assertEqual(code, 2)

    def test_generate_without_generator_returns_error(self):
        code, _ = self.run_cli("--generate", "--dataset", str(self.dataset))
        self.assertEqual(code, 2)

    def test_generate_uses_external_module(self):
        generator = self.root / "fake_generator.py"
        generator.write_text(
            "def generate_sql_for_question(question, exclude_question=None):\n"
            "    return 'SELECT actor_id FROM actor'\n",
            encoding="utf-8",
        )
        code, output = self.run_cli(
            "--generate",
            "--generator", str(generator),
            "--dataset", str(self.dataset),
            "--ddl", str(self.ddl),
        )
        self.assertEqual(code, 0)
        self.assertIn('"prediction_count": 2', output)

    def test_repository_data_files_are_loadable(self):
        dataset = load_records(Path(__file__).resolve().parents[1] / "data" / "q2sql_pairs.json")
        schema = load_schema(Path(__file__).resolve().parents[1] / "data" / "ddl_statements.yaml")
        self.assertEqual(len(dataset), 36)
        self.assertIn("actor", schema)
        self.assertIn("film", schema)


if __name__ == "__main__":
    unittest.main()
