"""Exercise concurrent study requests against the real HTTP and trace handlers."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading
import unittest
from unittest.mock import patch

import server
from tests import test_server_api
from tests.test_sequential_api import PROGRAMS, FIXTURES
from trace_store import TraceStore


class CompileQueueTests(unittest.TestCase):
    ADMIN_TOKEN = test_server_api.ServerApiTests.ADMIN_TOKEN
    setUp = test_server_api.ServerApiTests.setUp
    tearDown = test_server_api.ServerApiTests.tearDown
    post_json = test_server_api.ServerApiTests.post_json

    def session(self, dsl):
        folder, extension, task, _ = PROGRAMS[dsl]
        source = (FIXTURES / folder / f'easy.{extension}').read_text()
        status, data = self.post_json('/api/sessions', {
            'participant_id': 'queue-' + dsl, 'dsl': dsl, 'task_id': task, 'initial_source': ''
        })
        self.assertEqual(status, 201, data)
        return dict(session_id=data['session']['session_id'], source=source, dsl=dsl, task_id=task)

    def test_three_simultaneous_submissions_are_saved_once_and_recoverable(self):
        requests = [self.session(dsl) for dsl in PROGRAMS]
        ready = threading.Barrier(len(requests))

        def submit(request):
            ready.wait(timeout=5)
            return self.post_json('/api/submit', request)

        with ThreadPoolExecutor(max_workers=len(requests)) as pool:
            responses = list(pool.map(submit, requests))
        for request, (status, result) in zip(requests, responses):
            self.assertEqual(status, 200, result)
            self.assertTrue(result['submission']['passed'])
            self.assertTrue(result['trace_saved'])
            sid = request['session_id']
            event = {'seq': 1, 'type': 'submit.accepted', 'payload': {
                'execution_id': result['execution_id'], 'submission_id': result['submission']['submission_id']}}
            batch = dict(session_id=sid, batch_id='accept', events=[event])
            self.assertEqual(self.post_json('/api/events', batch)[1]['accepted'], 1)
            self.assertTrue(self.post_json('/api/events', batch)[1]['duplicate'])
            status, end = self.post_json('/api/sessions/end', dict(session_id=sid, final_source=request['source']))
            self.assertEqual(status, 200, end)
            self.assertEqual(end['progress']['current_task_id'], PROGRAMS[request['dsl']][3])

        server._trace_store = TraceStore(Path(self.temp_dir.name))
        for request, (_, result) in zip(requests, responses):
            sid = request['session_id']
            manifest = server.get_trace_store()._read_manifest(sid)
            self.assertEqual(manifest['participant_id'], 'queue-' + request['dsl'])
            self.assertEqual(manifest['execution_count'], 1)
            self.assertEqual(manifest['submission_count'], 1)
            self.assertEqual(manifest['final_code_state_id'], result['code_state_id'])
            events = server.get_admin_repository().get_events(sid)
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]['payload']['execution_id'], result['execution_id'])
            self.assertEqual(events[0]['payload']['submission_id'], manifest['passed_submission_id'])

    def test_timeout_is_not_a_failed_answer(self):
        request = self.session('idyll')
        with patch.object(server, '_compile_slots', threading.BoundedSemaphore(0)), \
             patch.object(server, 'COMPILE_QUEUE_TIMEOUT_SECONDS', 0.01):
            status, result = self.post_json('/api/submit', request)
        self.assertEqual(status, 429)
        self.assertNotIn('check', result)
        manifest = server.get_trace_store()._read_manifest(request['session_id'])
        self.assertEqual(manifest['execution_count'], 0)
        self.assertEqual(manifest['submission_count'], 0)

    def test_delayed_submit_cannot_overwrite_completed_trace(self):
        request = self.session('penrose')
        sid = request['session_id']
        started = threading.Event()
        resume = threading.Event()
        evaluate = server.evaluate_source

        def delayed(source, task_id):
            if source.endswith('  '):
                started.set()
                self.assertTrue(resume.wait(15))
            return evaluate(source, task_id)

        with patch.object(server, 'evaluate_source', delayed), ThreadPoolExecutor(1) as pool:
            queued = pool.submit(self.post_json, '/api/submit', {**request, 'source': request['source'] + '  '})
            self.assertTrue(started.wait(5))
            try:
                status, accepted = self.post_json('/api/submit', request)
                self.assertEqual(status, 200)
                status, _ = self.post_json('/api/sessions/end', dict(session_id=sid, final_source=request['source']))
                self.assertEqual(status, 200)
            finally:
                resume.set()
            self.assertEqual(queued.result()[0], 409)
        store = server.get_trace_store()
        manifest = store._read_manifest(sid)
        self.assertEqual(manifest['execution_count'], 1)
        self.assertEqual(manifest['submission_count'], 1)
        self.assertEqual(manifest['passed_submission_id'], accepted['submission']['submission_id'])
        with self.assertRaises(server.SessionConflict):
            store.end_session(sid, 'stale', expected_submission_id='older-id')
        self.assertEqual(store._read_manifest(sid), manifest)

    def test_full_queue_returns_without_grading(self):
        request = self.session('vega-lite')
        with patch.object(server, '_waiting_slots', threading.BoundedSemaphore(0)):
            status, response = self.post_json('/api/run', request)
        self.assertEqual(status, 429)
        self.assertEqual(response['error']['type'], 'QueueBusy')
        self.assertNotIn('check', response)
