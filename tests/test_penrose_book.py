"""Penrose feedback should identify the specific group, student or rule."""
from copy import deepcopy
from pathlib import Path
import unittest
from importlib import import_module
from unittest.mock import patch

from dsl_runtime import evaluate_runtime
from programming_checkers import check_task


FIXTURES = Path(__file__).parent / "fixtures/current/penrose"
EASY = "penrose-nested-v1"
HARD = "penrose-regions-v1"


def render(source):
    _, result = evaluate_runtime(source, "penrose-playground-v1")
    if not result["ok"]:
        raise AssertionError(result["error"])
    return result


class PenroseBookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.easy = (FIXTURES / "easy.substance").read_text()
        cls.hard = (FIXTURES / "hard.substance").read_text()
        cls.classroom = render(cls.easy)
        cls.clubs = render(cls.hard)

    def failures(self, task, source, result):
        check = check_task(task, result, source=source)
        return {test["id"] for test in check["tests"] if not test["passed"]}

    def test_sample_answers(self):
        for task, source, result, count in ((EASY, self.easy, self.classroom, 9), (HARD, self.hard, self.clubs, 147)):
            with self.subTest(task=task):
                check = check_task(task, result, source=source)
                self.assertTrue(check["passed"], check)
                self.assertEqual(check["passed_count"], count)

    def test_mislabeled_circle_only_flags_that_label(self):
        for name in "ABC":
            with self.subTest(name=name):
                diagram = deepcopy(self.classroom)
                diagram["evidence"]["labels"][name] = "X"
                self.assertEqual(self.failures(EASY, self.easy, diagram), {f"label-{name}"})

    def test_missing_school_does_not_fail_classroom_placement_in_grade(self):
        source = "Set A, B\nSubset(A, B)\nAutoLabel All"
        self.assertEqual(self.failures(EASY, source, render(source)), {"circle-C"})

    def test_missing_club_is_identified(self):
        source = "Set A\nAutoLabel All"
        failures = self.failures(HARD, source, render(source))
        self.assertIn("circle-U", failures)
        self.assertIn("circle-F", failures)
        self.assertNotIn("circle-A", failures)

    def test_comment_cannot_replace_a_where_condition(self):
        source = "Set U, A, B, C, D, E, F\nPoint student_i for i in [0, 11]\n"
        for pred in self.clubs["evidence"]["predicates"]:
            first, second = pred["args"]
            source += f"{pred['name']}({first}, {second})\n"
        source += "-- where i == 7\nAutoLabel All"
        self.assertEqual(self.failures(HARD, source, self.clubs), {"where"})

    def test_conflicting_rule_cannot_be_hidden_by_correct_drawing(self):
        diagram = deepcopy(self.clubs)
        diagram["evidence"]["predicates"].append({"name": "In", "args": ["student_0", "C"]})
        self.assertEqual(self.failures(HARD, self.hard + "\nIn(student_0, C)", diagram),
                         {"consistent-relations"})

    def test_all_hard_criteria_pass_for_the_school_diagram(self):
        check = check_task(HARD, self.clubs, source=self.hard)
        for test in check["tests"]:
            with self.subTest(criterion=test["id"]):
                self.assertTrue(test["passed"], test["message"])

    def test_each_hard_criterion_fails_for_a_concrete_mistake(self):
        checker = import_module("programming-checkers.penrose.task2_checker")
        parsed = checker.inspect_source(self.hard, None)
        # Compile the real fixture once. Change one piece of evidence at a time
        # so the layout solver cannot move another student to compensate.
        with patch.object(checker, "inspect_source", return_value=parsed):
            baseline = checker.check(self.clubs, HARD)
            for test in baseline["tests"]:
                key = test["id"]
                with self.subTest(criterion=key):
                    diagram = deepcopy(self.clubs)
                    evidence = diagram["evidence"]
                    shapes = evidence["shapes"]
                    if key == "compiled":
                        diagram["ok"] = False
                    elif key == "object-set":
                        evidence["objects"]["X"] = "Set"
                    elif key.startswith(("circle-", "dot-")):
                        del evidence["objects"][key.split("-")[1]]
                    elif key.startswith("label-"):
                        evidence["labels"][key.split("-")[1]] = " "
                    elif key == "consistent-relations":
                        evidence["predicates"].append({"name": "In", "args": ["student_4", "A"]})
                    elif key == "where":
                        for rule in parsed["rules"]:
                            rule["hasWhere"] = False
                    else:
                        relation, first, second = key.split("-")
                        if relation in ("NotIn", "Disjoint"):
                            shapes[first]["center"] = shapes[second]["center"]
                        else:
                            shapes[first]["center"] = [900, 900]
                    changed = checker.check(diagram, HARD)
                    failed = [unit["id"] for unit in changed["tests"] if not unit["passed"]]
                    self.assertIn(key, failed)
