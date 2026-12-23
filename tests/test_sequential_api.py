import json
from pathlib import Path
import unittest
from unittest.mock import patch

import server
from tests import test_server_api
from trace_store import TraceStore


FIXTURES = Path(__file__).parent / 'fixtures/current'
PROGRAMS = {
    'vega-lite': ('vegalite', 'json', 'vega-lite-bar-v1', 'vega-lite-linked-sales-v1'),
    'idyll': ('idyll', 'idyll', 'idyll-calculator-v2', 'idyll-scroll-story-v1'),
    'penrose': ('penrose', 'substance', 'penrose-nested-v1', 'penrose-regions-v1'),
}
SOURCES = [(FIXTURES / 'penrose' / f'{difficulty}.substance').read_text() for difficulty in ('easy', 'hard')]
TASKS = PROGRAMS['penrose'][2:]


class SequentialApiTests(unittest.TestCase):
    ADMIN_TOKEN = test_server_api.ServerApiTests.ADMIN_TOKEN
    setUp = test_server_api.ServerApiTests.setUp
    tearDown = test_server_api.ServerApiTests.tearDown
    post_json = test_server_api.ServerApiTests.post_json

    def identity(self, study='sequential-study'):
        return {'participant_id': 'sequential-user', 'dsl': 'penrose', 'recruitment': {'source': 'prolific', 'study_id': study, 'prolific_session_id': 'sequential-session', 'prolific_pid': 'sequential-user'}}

    def progress(self, study='sequential-study'):
        status, result = self.post_json('/api/progress', self.identity(study))
        self.assertEqual(status, 200)
        return result['progress']

    def session(self, index):
        status, result = self.post_json('/api/sessions', {**self.identity(), 'task_id': TASKS[index], 'initial_source': ''})
        self.assertEqual(status, 201, result)
        return result['session']['session_id']

    def submit(self, index, sid, source=None):
        return self.post_json('/api/submit', {'dsl': 'penrose', 'task_id': TASKS[index], 'source': SOURCES[index] if source is None else source, 'session_id': sid})

    def test_sequential_submissions_are_durable_and_scoped(self):
        initial = self.progress()
        self.assertEqual(initial['current_task_id'], TASKS[0])
        self.assertEqual([task['unlocked'] for task in initial['tasks']], [True, False])
        self.assertEqual(self.post_json('/api/run', {'dsl': 'penrose', 'task_id': TASKS[1], 'source': SOURCES[1]})[0], 400)
        first = self.session(0)
        status, failure = self.submit(0, first, 'Set A\nAutoLabel All')
        self.assertEqual(status, 200)
        self.assertFalse(failure['submission']['passed'])
        self.assertTrue(failure['trace_saved'])
        session_dir = server.get_trace_store()._session_dir(first)
        saved = json.loads((session_dir / 'submissions' / (failure['submission']['submission_id'] + '.json')).read_text())
        execution = json.loads((session_dir / 'executions' / saved['execution_id'] / 'result.json').read_text())
        self.assertEqual({True, False}, {unit['passed'] for unit in failure['check']['tests']})
        self.assertEqual(saved['check'], failure['check'])
        self.assertEqual(execution['compiler_result']['check'], saved['check'])
        self.assertEqual(self.progress()['current_task_id'], TASKS[0])
        with patch.object(server.get_trace_store(), 'record_execution', side_effect=OSError('execution save unavailable')):
            self.assertEqual(self.submit(0, first)[0], 500)
        self.assertEqual(self.progress()['current_task_id'], TASKS[0])
        for index in range(len(TASKS)):
            sid = first if index == 0 else self.session(index)
            status, accepted = self.submit(index, sid)
            self.assertEqual(status, 200, accepted)
            self.assertTrue(accepted['submission']['passed'], accepted['check'])
            self.assertTrue(accepted['trace_saved'])
            self.assertEqual(self.progress()['current_task_id'], TASKS[index], 'Submission must not unlock before final trace save')
            self.assertEqual(self.post_json('/api/sessions/end', {'session_id': sid, 'final_source': SOURCES[index] + '\nSet Other'})[0], 400)
            with patch.object(server.get_trace_store(), 'end_session', side_effect=OSError('save unavailable')):
                self.assertEqual(self.post_json('/api/sessions/end', {'session_id': sid, 'final_source': SOURCES[index]})[0], 500)
            self.assertEqual(self.progress()['current_task_id'], TASKS[index])
            status, ended = self.post_json('/api/sessions/end', {'session_id': sid, 'final_source': SOURCES[index]})
            self.assertEqual(status, 200, ended)
            self.assertEqual(ended['progress']['current_task_id'], TASKS[index + 1] if index + 1 < len(TASKS) else None)
            self.assertTrue(ended['progress']['tasks'][index]['completed'])
            before = server.get_trace_store()._read_manifest(sid)['submission_count']
            status, repeated = self.submit(index, sid)
            self.assertEqual(status, 200)
            self.assertEqual(repeated['submission']['submission_id'], accepted['submission']['submission_id'])
            self.assertEqual(server.get_trace_store()._read_manifest(sid)['submission_count'], before)
            self.assertEqual(self.submit(index, sid, SOURCES[index] + '\nSet Other')[0], 400, 'Completed sessions must stay immutable')
            self.assertEqual(self.post_json('/api/sessions/end', {'session_id': sid, 'final_source': SOURCES[index] + '\nSet Other'})[0], 400)
        self.assertTrue(self.progress()['completed'])
        self.assertEqual(self.progress('another-study')['current_task_id'], TASKS[0])
        server._trace_store = TraceStore(server.get_trace_store().root)
        self.assertTrue(self.progress()['completed'], 'Progress must survive a fresh store instance')

    @patch.dict('os.environ', PROLIFIC_COMPLETION_URL='https://app.prolific.com/submissions/complete?cc=STALETEST')
    def test_all_six_tasks_require_passing_submissions_in_order(self):
        for dsl, (directory, extension, easy, hard) in PROGRAMS.items():
            identity = {**self.identity(), 'dsl': dsl, 'participant_id': 'all-solutions-user'}
            self.assertEqual(self.post_json('/api/sessions', {**identity, 'task_id': hard})[0], 400)
            for difficulty, task_id in [('easy', easy), ('hard', hard)]:
                with self.subTest(task=task_id):
                    status, created = self.post_json('/api/sessions', {**identity, 'task_id': task_id, 'initial_source': ''})
                    self.assertEqual(status, 201, created)
                    sid = created['session']['session_id']
                    source = (FIXTURES / directory / f'{difficulty}.{extension}').read_text()
                    request = {'dsl': dsl, 'task_id': task_id, 'session_id': sid, 'source': source}
                    wrong_source = 'invalid [' if difficulty == 'easy' else (FIXTURES / directory / f'easy.{extension}').read_text()
                    status, rejected = self.post_json('/api/submit', {**request, 'source': wrong_source})
                    self.assertEqual(status, 200, rejected)
                    if difficulty == 'hard':
                        self.assertTrue(rejected['ok'], 'The easy solution should compile but fail the hard checks')
                    self.assertFalse(rejected['submission']['passed'])
                    self.assertEqual(self.post_json('/api/progress', identity)[1]['progress']['current_task_id'], task_id)
                    status, accepted = self.post_json('/api/submit', request)
                    self.assertEqual(status, 200, accepted)
                    self.assertTrue(accepted['check']['passed'], accepted['check'])
                    self.assertTrue(accepted['trace_saved'])
                    status, finalized = self.post_json('/api/sessions/end', {'session_id': sid, 'final_source': source})
                    self.assertEqual(status, 200, finalized)
                    self.assertNotIn('completion_url', accepted)
                    self.assertNotIn('completion_url', finalized)
                    status, restored = self.post_json('/api/progress', identity)
                    self.assertEqual(status, 200)
                    self.assertNotIn('completion_url', restored)
                    self.assertEqual(restored['progress'], finalized['progress'])
                    progress = finalized['progress']
                    self.assertEqual(progress['current_task_id'], hard if difficulty == 'easy' else None)
                    self.assertEqual([task['completed'] for task in progress['tasks']], [True, difficulty == 'hard'])
                    self.assertEqual(progress['completed'], difficulty == 'hard')


if __name__ == '__main__':
    unittest.main()
