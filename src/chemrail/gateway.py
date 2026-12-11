from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import urlsplit

from .commands import OPERATIONS, run
from .failures import LabFault
from .ledger import connect

LIMIT = 256 * 1024


def problem(error):
    return {'error': error.code, 'message': str(error)}


class Counter(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(4)
        super().setup()

    def reply(self, status, data):
        wire = json.dumps(data, ensure_ascii=True).encode('ascii')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(wire)))
        self.end_headers()
        self.wfile.write(wire)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/healthz':
            self.reply(200, {'ready': True, 'station': 'chemrail'})
        elif path == '/routes':
            self.reply(200, {'POST': ['/lab/' + action for action in sorted(OPERATIONS)]})
        else:
            self.reply(404, {'error': 'missing'})

    def do_POST(self):
        prefix = '/lab/'
        endpoint = urlsplit(self.path).path
        if not endpoint.startswith(prefix):
            self.reply(404, {'error': 'missing'})
            return
        try:
            size = int(self.headers.get('Content-Length', ''))
            if not 0 < size <= LIMIT:
                raise ValueError('invalid request size')
            wire = self.rfile.read(size)
            if len(wire) != size:
                raise ValueError('request body is truncated')
            data = json.loads(wire)
        except (ValueError, TimeoutError) as trouble:
            self.reply(400, problem(LabFault('input', str(trouble))))
            return
        try:
            with connect(self.server.ledger) as db:
                value = run(db, endpoint[len(prefix):], data)
        except LabFault as fault:
            self.reply({'input': 400, 'missing': 404}.get(fault.code, 409), problem(fault))
        else:
            self.reply(200, value)


def bind(ledger, host, port):
    counter = ThreadingHTTPServer((host, port), Counter)
    counter.ledger = ledger
    return counter
