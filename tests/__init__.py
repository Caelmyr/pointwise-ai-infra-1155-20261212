import unittest

from chemrail.commands import run
from chemrail.failures import LabFault
from chemrail.ledger import connect


def slide(witness, stock, first, second, weight=1, revision=0, active=True):
    return {
        'witness': witness,
        'stock': stock,
        'first': first,
        'second': second,
        'weight': weight,
        'revision': revision,
        'active': active,
    }


class LabCase(unittest.TestCase):
    def setUp(self):
        scope = connect(':memory:')
        self.db = scope.__enter__()
        self.addCleanup(scope.__exit__, None, None, None)
        self.call('register', name='双通道')

    def call(self, op, **body):
        return run(self.db, op, {'lab': 'main', **body})

    def fails(self, code, op, **body):
        with self.assertRaises(LabFault) as failure:
            self.call(op, **body)
        self.assertEqual(failure.exception.code, code)
        return str(failure.exception)

    def load(self, a=30, b=30):
        self.call('load', stock='A', quantity=a)
        self.call('load', stock='B', quantity=b)

    def calibrated(self, a=30, b=30):
        self.load(a, b)
        self.call('ingest', group='north', slides=[slide('a1', 'A', -2, -2), slide('a2', 'A', 1, 1, 2)])
        self.call('ingest', group='south', slides=[slide('b1', 'B', 4, 4)])
        self.call('seal')

    def plan(self, parts=None, first=2, second=2, plan='fixed'):
        if parts is None:
            parts = [{'stock': 'A', 'share': '1/2'}, {'stock': 'B', 'share': '1/2'}]
        return self.call('prepare', plan=plan, parts=parts, target={'first': first, 'second': second})

    def draw(self, request='first', volume=6):
        return self.call('dispense', plan='fixed', request=request, volume=volume)
