import json
from pathlib import Path
import subprocess
import unittest

from programming_checkers import CHECKER_FILES, check_task
from study_tasks import DSL_TASK_CATALOG

ROOT = Path(__file__).resolve().parents[1]


class ProgrammingCheckerRegistryTests(unittest.TestCase):
    def test_all_six_catalog_tasks_have_distinct_task_files(self):
        expected = {}
        for dsl, group in DSL_TASK_CATALOG.items():
            folder = 'vegalite' if dsl == 'vega-lite' else dsl
            suffix = 'cjs' if dsl == 'idyll' else 'py'
            for index, task in enumerate(group['tasks'], 1):
                expected[task['id']] = f'{folder}/task{index}_checker.{suffix}'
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

    def test_idyll_modules_export_callable_checkers(self):
        script = "const fs=require('fs');const path=require('path');const entries=JSON.parse(fs.readFileSync('programming-checkers/registry.json','utf8'));for(const file of Object.values(entries).filter(file=>file.endsWith('.cjs'))){if(typeof require(path.resolve('programming-checkers',file)).check!=='function')throw Error(file);}"
        child = subprocess.run(['node', '-e', script], cwd=ROOT, text=True, capture_output=True, timeout=10)
        self.assertEqual(0, child.returncode, child.stdout + child.stderr)


if __name__ == '__main__':
    unittest.main()
