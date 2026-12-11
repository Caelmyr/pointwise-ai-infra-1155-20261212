from pathlib import Path
from tempfile import TemporaryDirectory

from chemrail.commands import run
from chemrail.ledger import connect
from tests import LabCase, slide


class TestDraws(LabCase):
    def test_draw_moves_exact_positive_shares(self):
        self.calibrated()
        self.plan()
        draw = self.draw('req', 8)
        self.assertEqual(draw['target'], {'first': '2', 'second': '2'})
        self.assertEqual(draw['strokes'], [
            {'socket': 0, 'stock': 'A', 'amount': 4, 'start': 0, 'stop': 4},
            {'socket': 1, 'stock': 'B', 'amount': 4, 'start': 0, 'stop': 4},
        ])
        self.assertEqual(self.call('meter')['positions'], [4, 4])

    def test_fractional_device_amount_has_no_partial_side_effects(self):
        self.calibrated()
        self.plan()
        initial = self.call('inventory')
        self.fails('part-volume', 'dispense', plan='fixed', volume=5, request='x')
        self.assertEqual(self.call('inventory'), initial)
        self.assertEqual(self.call('meter')['positions'], [0, 0])
        self.assertEqual(self.call('receipts', plan='fixed')['receipts'], [])

    def test_retry_preserves_result_and_rejects_changed_volume(self):
        self.calibrated()
        self.plan()
        first = self.draw('once', 6)
        self.draw('second', 8)
        self.assertEqual(self.draw('once', 6), first)
        self.fails('conflict', 'dispense', plan='fixed', volume=8, request='once')
        self.assertEqual(self.call('meter')['positions'], [7, 7])
        self.assertEqual(len(self.call('receipts', plan='fixed')['receipts']), 2)

    def test_cold_reopen_replays_receipt_before_novel_draw(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'bench.sqlite3'
            with connect(path) as db:
                inputs = [
                    ('register', {'name': '光学架'}),
                    ('load', {'stock': 'A', 'quantity': 40}),
                    ('ingest', {'group': 's', 'slides': [slide('a', 'A', 1, 2)]}),
                    ('seal', {}),
                    ('prepare', {'plan': 'p', 'parts': [{'stock': 'A', 'share': '1'}],
                                 'target': {'first': 1, 'second': 2}}),
                ]
                for op, body in inputs:
                    run(db, op, {'lab': 'l', **body})
                body = {'lab': 'l', 'plan': 'p', 'request': 'a', 'volume': 4}
                first = run(db, 'dispense', body)
            with connect(path) as db:
                self.assertEqual(run(db, 'dispense', body), first)
                fresh = run(db, 'dispense', {**body, 'request': 'b'})
                self.assertEqual(fresh['strokes'][0]['start'], 4)
                self.assertEqual(fresh['strokes'][0]['stop'], 8)

    def test_history_pages_actual_commits(self):
        self.calibrated()
        self.plan()
        for request in ('a', 'b', 'c'):
            self.draw(request, 2)
        first = self.call('receipts', plan='fixed', limit=2)
        tail = self.call('receipts', plan='fixed', limit=2, after=first['next'])
        self.assertEqual([row['request'] for row in first['receipts']], ['a','b'])
        self.assertEqual([row['request'] for row in tail['receipts']], ['c'])
        self.assertIsNone(tail['next'])

    def test_invalid_quantities_are_not_replayed(self):
        self.calibrated()
        self.plan()
        for volume in (False, -1, 0, 3.0, 10**9):
            self.fails('input', 'dispense', plan='fixed', volume=volume, request='request')
        self.assertEqual(self.call('verify')['draws'], 0)

    def test_failing_whole_dose_can_be_retried_with_same_id(self):
        self.calibrated()
        self.plan()
        self.fails('part-volume', 'dispense', plan='fixed', request='use', volume=3)
        done = self.draw('use', 4)
        self.assertEqual(done['volume'], 4)
        self.assertEqual([leg['amount'] for leg in done['strokes']], [2, 2])
        self.assertEqual(self.call('receipts', plan='fixed')['receipts'], [done])

    def test_unequal_shares_use_both_exact_reservoir_debits(self):
        self.calibrated()
        parts = [
            {'stock': 'A', 'share': '1/3'},
            {'stock': 'B', 'share': '2/3'},
        ]
        self.plan(parts=parts, first='8/3', second='8/3')
        receipt = self.draw('large', 9)
        self.assertEqual(receipt['target'], {'first': '8/3', 'second': '8/3'})
        self.assertEqual(
            [(item['stock'], item['start'], item['stop']) for item in receipt['strokes']],
            [('A', 0, 3), ('B', 0, 6)],
        )
        remaining = self.call('inventory')['cartridges']
        self.assertEqual([row['remaining'] for row in remaining], [27, 24])
        self.assertEqual(self.call('traveler')['receipt_count'], 1)
        self.assertTrue(self.call('verify')['ok'])
