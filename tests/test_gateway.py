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
