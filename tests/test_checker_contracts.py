"""Check the six active rubrics through the platform's Run and Submit evaluator."""
import json
from pathlib import Path
import unittest

from server import evaluate_source
from study_tasks import TASK_DSL

ROOT = Path(__file__).resolve().parents[1]
RUBRICS = json.loads((ROOT / "programming-checkers/criteria.json").read_text())["tasks"]
EXTENSIONS = {"idyll": "idyll", "penrose": "substance", "vegalite": "json"}


def answer(task):
    filename = task["difficulty"] + "." + EXTENSIONS[task["dsl"]]
    return (ROOT / "tests/fixtures/current" / task["dsl"] / filename).read_text()


class CheckerContractTests(unittest.TestCase):
    def test_all_current_answers_return_the_full_rubric(self):
        self.assertEqual(set(TASK_DSL), {task["task_id"] for task in RUBRICS})
        self.assertEqual([len(task["criteria"]) for task in RUBRICS], [13, 25, 9, 147, 20, 41])
        for task in RUBRICS:
            task_id = task["task_id"]
            with self.subTest(task=task_id):
                status, result = evaluate_source(answer(task), task_id)
                self.assertEqual(200, status)
                self.assertTrue(result["ok"], result.get("error"))
                check = result["check"]
                self.assertEqual(task_id, check["task_id"])
                self.assertTrue(check["passed"], check)
                self.assertEqual(check["total_count"], len(task["criteria"]))
                self.assertEqual(check["total_count"], check["passed_count"])
                self.assertEqual([{"id": unit["id"], "label": unit["label"]} for unit in check["tests"]],
                                 task["criteria"])
                for unit in check["tests"]:
                    self.assertIs(unit["passed"], True)
                    self.assertTrue(unit["label"] and unit["message"])

    def test_equivalent_school_layouts(self):
        task = next(task for task in RUBRICS if task["task_id"] == "penrose-regions-v1")
        source = answer(task)
        variants = [
            source.replace("Set U, A, B, C, D, E, F", "Set A, B, C, D, E, F, U"),
            source.replace("Disjoint(E, A)\n", ""),
        ]
        for variant in variants:
            with self.subTest(first_line=variant.splitlines()[0]):
                self.assertNotEqual(source, variant)
                _, result = evaluate_source(variant, task["task_id"])
                self.assertTrue(result["ok"], result.get("error"))
                self.assertTrue(result["check"]["passed"], [item["id"] for item in result["check"]["tests"] if not item["passed"]])

    def test_plausible_mistakes_fail_the_intended_check(self):
        changes = {
            "vega-lite-bar-v1": ('"sum"', '"mean"', "total-books"),
            "vega-lite-linked-sales-v1": ('"value": 120', '"value": 110', "slider-default"),
            "penrose-nested-v1": ("Subset(A, B)", "Subset(B, A)", "Subset-A-B"),
            "penrose-regions-v1": ("Set U, A, B, C, D, E, F", "Set U, A, B, C, D, E, F, X", "object-set"),
            "idyll-calculator-v2": ("quantity * unitPrice", "quantity + unitPrice", "reactive-results"),
            "idyll-scroll-story-v1": ("row.sales > threshold", "row.sales >= threshold", "chart-stages"),
        }
        for task in RUBRICS:
            task_id = task["task_id"]
            before, after, criterion = changes[task_id]
            with self.subTest(task=task_id):
                source = answer(task)
                self.assertIn(before, source)
                status, result = evaluate_source(source.replace(before, after), task_id)
                self.assertEqual(200, status)
                self.assertTrue(result["ok"], result.get("error"))
                self.assertFalse(result["check"]["passed"])
                self.assertIn(criterion, [unit["id"] for unit in result["check"]["tests"] if not unit["passed"]])

    def test_compilation_errors_are_visible_as_failed_checks(self):
        for task_id in TASK_DSL:
            with self.subTest(task=task_id):
                _, result = evaluate_source("invalid [", task_id)
                self.assertFalse(result["ok"])
                self.assertFalse(result["check"]["passed"])
                self.assertTrue(result["check"]["tests"][0]["message"])
