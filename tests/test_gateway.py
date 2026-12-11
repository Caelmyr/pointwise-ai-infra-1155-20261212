import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from chemrail.gateway import bind


class TestGateway(unittest.TestCase):
    def test_cli_normal_chain(self):
        run = subprocess.run(
            [sys.executable, '-m', 'chemrail', '--ledger', ':memory:', 'demo'],
            capture_output=True,
            text=True,
            check=True,
            timeout=4,
        )
        received = json.loads(run.stdout)
        self.assertEqual(received['verification']['positions'], [6, 6])
        self.assertTrue(received['verification']['ok'])
        self.assertEqual(received['inventory']['remaining'], 84)

    def test_http_auto_recipe_swap_and_continuation(self):
        with TemporaryDirectory() as folder, bind(str(Path(folder) / 'lab.sqlite3'), '127.0.0.1', 0) as server:
            thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01})
            thread.start()
            try:
                url = f'http://127.0.0.1:{server.server_port}'

                def post(action, body):
                    request = Request(url + '/lab/' + action,
                                      data=json.dumps(body).encode(),
                                      headers={'Content-Type': 'application/json'})
                    with urlopen(request, timeout=2) as response:
                        return json.load(response)

                def reading(witness, stock, first, second):
                    return {'witness': witness, 'revision': 0, 'stock': stock,
                            'first': first, 'second': second, 'weight': 1}

                post('register', {'lab': 'h', 'name': '验收'})
                for stock in 'ABCD':
                    post('load', {'lab': 'h', 'stock': stock, 'quantity': 40})
                post('ingest', {'lab': 'h', 'group': 'plate1', 'slides': [
                    reading('a1', 'A', 0, 0), reading('d1', 'D', 3, 0)]})
                post('ingest', {'lab': 'h', 'group': 'plate2', 'slides': [
                    reading('b1', 'B', 4, 4), reading('c1', 'C', 0, 6)]})
                post('seal', {'lab': 'h'})
                chosen = post('prepare', {'lab': 'h', 'plan': 'mix',
                                          'target': {'first': 2, 'second': 2}})
                self.assertEqual([(part['stock'], part['share']) for part in chosen['parts']],
                                 [('A', '1/2'), ('B', '1/2')])
                first = post('dispense', {'lab': 'h', 'plan': 'mix',
                                          'request': 'first', 'volume': 6})
                swapped = post('reindex', {'lab': 'h', 'version': 0, 'dials': [
                    {'socket': 0, 'tick': 2}, {'socket': 1, 'tick': 1}]})
                self.assertEqual(swapped['positions'], [3, 3])
                self.assertEqual(swapped['at_mark'], [False, True])
                # Original request replays its receipt; new ones follow the real state.
                self.assertEqual(post('dispense', {'lab': 'h', 'plan': 'mix',
                                                   'request': 'first', 'volume': 6}), first)
                second = post('dispense', {'lab': 'h', 'plan': 'mix',
                                           'request': 'second', 'volume': 6})
                self.assertEqual([(leg['start'], leg['stop']) for leg in second['strokes']],
                                 [(3, 6), (3, 6)])
                with self.assertRaises(HTTPError) as error:
                    post('dispense', {'lab': 'h', 'plan': 'mix',
                                      'request': 'two', 'volume': 2})
                with error.exception as response:
                    self.assertEqual(response.code, 409)
                    self.assertEqual(json.load(response)['error'], 'detent')
                twelve = post('dispense', {'lab': 'h', 'plan': 'mix',
                                           'request': 'twelve', 'volume': 12})
                self.assertEqual([(leg['start'], leg['stop']) for leg in twelve['strokes']],
                                 [(6, 12), (6, 12)])
                review = post('verify', {'lab': 'h'})
                self.assertTrue(review['ok'])
                self.assertEqual(review['positions'], [12, 12])
                self.assertEqual(review['draws'], 3)
            finally:
                server.shutdown()
                thread.join(timeout=1)

    def test_http_health_and_structured_request_failure(self):
        with TemporaryDirectory() as folder, bind(str(Path(folder) / 'lab.sqlite3'), '127.0.0.1', 0) as server:
            thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01})
            thread.start()
            try:
                url = f'http://127.0.0.1:{server.server_port}'
                with urlopen(url + '/healthz', timeout=2) as response:
                    self.assertTrue(json.load(response)['ready'])
                with urlopen(url + '/routes', timeout=2) as response:
                    self.assertIn('/lab/dispense', json.load(response)['POST'])
                request = Request(url + '/lab/register', data=b'{"lab":"site", "name":"check"}')
                with urlopen(request, timeout=2) as response:
                    self.assertEqual(json.load(response)['lab'], 'site')
                bad = Request(url + '/lab/load', data=b'{"lab":"site","stock":"A","quantity":0}')
                with self.assertRaises(HTTPError) as error:
                    urlopen(bad, timeout=2)
                with error.exception as response:
                    self.assertEqual(response.code, 400)
                    self.assertEqual(json.load(response)['error'], 'input')
            finally:
                server.shutdown()
                thread.join(timeout=1)
