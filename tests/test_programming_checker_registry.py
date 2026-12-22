import json
from pathlib import Path
from importlib import import_module
import unittest

from programming_checkers import CHECKER_FILES, check_task
from study_tasks import DSL_TASK_CATALOG

ROOT = Path(__file__).resolve().parents[1]


class ProgrammingCheckerRegistryTests(unittest.TestCase):
    def test_all_six_catalog_tasks_have_distinct_task_files(self):
        expected = {}
        for dsl, group in DSL_TASK_CATALOG.items():
            folder = 'vegalite' if dsl == 'vega-lite' else dsl
            for index, task in enumerate(group['tasks'], 1):
                expected[task['id']] = f'{folder}/task{index}_checker.py'
        self.assertEqual(expected, CHECKER_FILES)
        self.assertEqual(6, len(set(CHECKER_FILES.values())))
        for relative in CHECKER_FILES.values():
            self.assertTrue((ROOT / 'programming-checkers' / relative).is_file(), relative)

    def test_missing_source_fails_closed_for_source_dependent_rubrics(self):
        for task in ['penrose-regions-v1', 'vega-lite-bar-v1', 'vega-lite-linked-sales-v1']:
            with self.subTest(task=task):
                result = check_task(task, {'ok': True, 'evidence': {}})
                self.assertFalse(result['passed'])
                self.assertIn('source', result['tests'][0]['message'])

    def test_all_modules_export_callable_python_checkers(self):
        for relative in CHECKER_FILES.values():
            module = relative.removesuffix('.py').replace('/', '.')
            checker = import_module(f'programming-checkers.{module}')
            self.assertTrue(callable(checker.check), relative)


if __name__ == '__main__':
    unittest.main()
