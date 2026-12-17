"""Penrose feedback should identify the specific group, student or rule."""
from copy import deepcopy
from pathlib import Path
import unittest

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
        for task, source, result, count in ((EASY, self.easy, self.classroom, 9), (HARD, self.hard, self.clubs, 34)):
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

    def test_partial_diagram_omits_dependent_checks(self):
        source = "Set A\nAutoLabel All"
        self.assertEqual(self.failures(HARD, source, render(source)), {"circle-U", "circle-B", "circle-C", "students"})

    def test_missing_club_label_does_not_flag_students_or_vice_versa(self):
        for name, expected in (("B", "circle-labels"), ("p_3", "student-labels")):
            with self.subTest(name=name):
                diagram = deepcopy(self.clubs)
                diagram["evidence"]["labels"][name] = " "
                self.assertEqual(self.failures(HARD, self.hard, diagram), {expected})

    def test_wrong_student_position_only_flags_the_changed_membership(self):
        diagram = deepcopy(self.clubs)
        shapes = diagram["evidence"]["shapes"]
        shapes["p_0"]["center"] = shapes["p_1"]["center"]
        self.assertEqual(self.failures(HARD, self.hard, diagram), {"NotIn-p_0-B"})

    def test_lucky_dot_position_does_not_replace_a_missing_statement(self):
        for name, expected in (("In", "membership-in"), ("NotIn", "membership-out")):
            with self.subTest(name=name):
                source = self.hard.replace(f"\n{name}(p_i, A)", "\n-- omitted ")
                diagram = deepcopy(self.clubs)
                facts = diagram["evidence"]["predicates"]
                facts[:] = [p for p in facts if not (p["name"] == name and p["args"][1] == "A")]
                self.assertEqual(self.failures(HARD, source, diagram), {expected})

    def test_comment_cannot_replace_a_where_condition(self):
        source = self.hard.replace("NotIn(p_i, B) for i in [0, 3] where", "NotIn(p_0, B)\nNotIn(p_3, B)\n-- where")
        self.assertEqual(self.failures(HARD, source, self.clubs), {"where"})

    def test_conflicting_rule_cannot_be_hidden_by_correct_drawing(self):
        diagram = deepcopy(self.clubs)
        diagram["evidence"]["predicates"].append({"name": "In", "args": ["p_0", "C"]})
        self.assertEqual(self.failures(HARD, self.hard + "\nIn(p_0, C)", diagram), {"consistent-relations"})
