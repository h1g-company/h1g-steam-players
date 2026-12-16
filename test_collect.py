"""Regression tests for Steam API failures and saved-batch continuation."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import collect


def http(code):
    return HTTPError('https://api.steampowered.com/', code, 'test', {}, None)


class RetryTests(unittest.TestCase):
    @patch('collect.time.sleep')
    @patch('collect.fetch', side_effect=[http(502), http(503), 42])
    def test_transient_http_then_success(self, fetch, sleep):
        self.assertEqual(collect.fetch_with_retry(1), 42)
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @patch('collect.time.sleep')
    @patch('collect.fetch', side_effect=[URLError('temporary'), TimeoutError(), 0])
    def test_network_retry_and_real_zero(self, fetch, sleep):
        self.assertEqual(collect.fetch_with_retry(1), 0)
        self.assertEqual(fetch.call_count, 3)

    @patch('collect.time.sleep')
    @patch('collect.fetch', side_effect=[http(504), http(504), http(504)])
    def test_retry_exhausted(self, fetch, sleep):
        with self.assertRaises(HTTPError):
            collect.fetch_with_retry(1)
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_no_retry_for_unavailable_or_rate_limit(self):
        for code in (404, 410, 429):
            with self.subTest(code=code), patch('collect.fetch', side_effect=http(code)) as fetch, patch('collect.time.sleep') as sleep:
                with self.assertRaises(HTTPError):
                    collect.fetch_with_retry(1)
                self.assertEqual(fetch.call_count, 1)
                sleep.assert_not_called()


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.temp.name)
        Path('games.json').write_text(json.dumps([{'appid': i} for i in (1, 2, 3, 4)]), encoding='utf-8')
        self.env = patch.dict(os.environ, {'GITHUB_RUN_ID': 'test-run', 'H1G_BATCH_SIZE': '2', 'H1G_BATCH_OFFSET': '0'})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.sleep = patch('collect.time.sleep')
        self.sleep.start()
        self.addCleanup(self.sleep.stop)

    def status(self):
        return collect.read_json(collect.STATUS, {})

    def test_partial_error_continues_next_batch_and_preserves_history(self):
        previous = [{'timestamp': '2026-12-15T00:00:00+00:00', 'players': 13}]
        collect.write_json(collect.DATA / '1.json', previous)
        with patch('collect.fetch_with_retry', side_effect=[http(502), 7]):
            collect.main()
        self.assertEqual(self.status()['processed'], 2)
        self.assertEqual(self.status()['ok'], 1)
        self.assertFalse(self.status()['processed_all'])
        with patch.dict(os.environ, {'H1G_BATCH_OFFSET': '2'}), patch('collect.fetch_with_retry', side_effect=[0, http(404)]), contextlib.redirect_stdout(io.StringIO()) as stdout:
            collect.main()
        status = self.status()
        self.assertEqual(status['processed'], 4)
        self.assertEqual(status['ok'], 2)
        self.assertTrue(status['processed_all'])
        self.assertFalse(status['complete'])
        self.assertEqual(status['errors'], [{'appid': 1, 'error': 'HTTP 502'}])
        self.assertEqual(status['unavailable'], [{'appid': 4, 'http': 404}])
        self.assertEqual(collect.read_json(collect.DATA / '1.json', []), previous)
        self.assertEqual(collect.read_json(collect.DATA / '3.json', [])[-1]['players'], 0)
        self.assertFalse((collect.DATA / '4.json').exists())
        self.assertIn('::warning::', stdout.getvalue())

    def test_rate_limit_stops_immediately(self):
        with patch('collect.fetch_with_retry', side_effect=http(429)) as fetch, self.assertRaises(SystemExit) as exc:
            collect.main()
        self.assertEqual(exc.exception.code, 1)
        self.assertEqual(fetch.call_count, 1)
        self.assertTrue(self.status()['rate_limited'])
        self.assertFalse(self.status()['processed_all'])

    def test_all_errors_fail_after_processing(self):
        with patch.dict(os.environ, {'H1G_BATCH_SIZE': '0'}), patch('collect.fetch_with_retry', side_effect=http(502)) as fetch, self.assertRaises(SystemExit) as exc:
            collect.main()
        self.assertEqual(exc.exception.code, 1)
        self.assertEqual(fetch.call_count, 4)
        self.assertEqual(self.status()['ok'], 0)
        self.assertTrue(self.status()['processed_all'])
        self.assertFalse(self.status()['complete'])

    def test_corrupt_local_history_is_fatal(self):
        collect.DATA.mkdir()
        (collect.DATA / '1.json').write_text('invalid JSON', encoding='utf-8')
        with patch('collect.fetch_with_retry', return_value=1), self.assertRaises(json.JSONDecodeError):
            collect.main()
        self.assertEqual((collect.DATA / '1.json').read_text(encoding='utf-8'), 'invalid JSON')

    def test_normal_collection_is_complete(self):
        with patch.dict(os.environ, {'H1G_BATCH_SIZE': '0'}), patch('collect.fetch_with_retry', side_effect=[1, 0, http(404), 4]):
            collect.main()
        self.assertTrue(self.status()['complete'])
        self.assertTrue(self.status()['processed_all'])
        self.assertEqual(self.status()['ok'], 3)


if __name__ == '__main__':
    unittest.main()
