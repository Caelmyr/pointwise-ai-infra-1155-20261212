import json
from pathlib import Path
from tempfile import TemporaryDirectory

from chemrail.commands import run
from chemrail.ledger import connect
from chemrail.contrast.contracts import Signal
from chemrail.contrast.protocol import candidates
from tests import LabCase, slide

# Full-window calibration used for the acceptance story.
CALIBRATION = (
    {'witness': 'a1', 'revision': 0, 'stock': 'A', 'first': 0, 'second': 0, 'weight': 1},
    {'witness': 'b1', 'revision': 0, 'stock': 'B', 'first': 4, 'second': 4, 'weight': 1},
    {'witness': 'c1', 'revision': 0, 'stock': 'C', 'first': 0, 'second': 6, 'weight': 1},
    {'witness': 'd1', 'revision': 0, 'stock': 'D', 'first': 3, 'second': 0, 'weight': 1},
)


class AutoRecipeCase(LabCase):
    def four_stocks(self):
        for stock in 'ABCD':
            self.call('load', stock=stock, quantity=40)

    def shards(self, groups):
        for index, rows in enumerate(groups):
            self.call('ingest', group=f'plate{index}', slides=list(rows))

    def auto(self, first=2, second=2, plan='mix'):
        return self.call('prepare', plan=plan, target={'first': first, 'second': second})


class TestAutoRecipe(AutoRecipeCase):
    def test_full_window_selects_priority_blend(self):
        self.four_stocks()
        self.shards([CALIBRATION[:2], CALIBRATION[2:]])
        self.call('seal')
        chosen = self.auto()
        self.assertEqual(chosen['parts'], [
            {'socket': 0, 'stock': 'A', 'share': '1/2'},
            {'socket': 1, 'stock': 'B', 'share': '1/2'},
        ])
        draw = self.call('dispense', plan='mix', request='first', volume=6)
        self.assertEqual([leg['amount'] for leg in draw['strokes']], [3, 3])
        self.assertTrue(self.call('verify')['ok'])

    def test_equivalent_evidence_sharded_reordered_or_retried_books_the_same_plan(self):
        variants = [
            [CALIBRATION[:2], CALIBRATION[2:]],
            [CALIBRATION[2:], CALIBRATION[:2]],
            [CALIBRATION],
            [[row] for row in CALIBRATION],
            [CALIBRATION[1:3], CALIBRATION[:1], CALIBRATION[3:]],
            [CALIBRATION[3:], CALIBRATION[1:3], CALIBRATION[:1]],
        ]
        plans = []
        for index, groups in enumerate(variants):
            lab = f'shard{index}'
            self.call('register', lab=lab, name='分片')
            for stock in 'ABCD':
                self.call('load', lab=lab, stock=stock, quantity=40)
            for tray, rows in enumerate(groups):
                self.call('ingest', lab=lab, group=f'g{tray}', slides=list(rows))
                # Whole-tray retry must not double the evidence or shift the plan.
                self.call('ingest', lab=lab, group=f'g{tray}', slides=list(rows))
            self.call('seal', lab=lab)
            plans.append(self.call('prepare', lab=lab, plan='mix',
                                   target={'first': 2, 'second': 2})['parts'])
        self.assertEqual(len({json.dumps(plan, sort_keys=True) for plan in plans}), 1)
        self.assertEqual(plans[0], [
            {'socket': 0, 'stock': 'A', 'share': '1/2'},
            {'socket': 1, 'stock': 'B', 'share': '1/2'},
        ])

    def test_masked_revision_removes_its_stock_from_selection(self):
        self.four_stocks()
        self.shards([CALIBRATION[:2], CALIBRATION[2:]])
        # A later revision masks B; only C/D can still reach (2,2).
        self.call('ingest', group='revise', slides=[
            slide('b1', 'B', 4, 4, revision=1, active=False),
        ])
        self.call('seal')
        chosen = self.auto()
        self.assertEqual(
            [(part['stock'], part['share']) for part in chosen['parts']],
            [('C', '1/3'), ('D', '2/3')],
        )

    def test_no_exact_recipe_books_nothing_and_keeps_stock(self):
        self.four_stocks()
        self.shards([CALIBRATION])
        self.call('seal')
        before = self.call('inventory')
        self.fails('profile', 'prepare', plan='mix', target={'first': 5, 'second': 2})
        self.fails('missing', 'plan', plan='mix')
        self.assertIsNone(self.call('traveler')['plan'])
        self.assertEqual(self.call('inventory'), before)
        self.assertEqual(self.call('meter')['positions'], [0, 0])

    def test_auto_requires_sealed_window(self):
        self.four_stocks()
        self.shards([CALIBRATION])
        self.fails('conflict', 'prepare', plan='mix', target={'first': 2, 'second': 2})
        self.call('seal')
        self.auto()

    def test_single_cartridge_match_precedes_blends(self):
        self.four_stocks()
        self.shards([CALIBRATION])
        self.call('seal')
        chosen = self.auto(first=4, second=4)
        self.assertEqual(chosen['parts'], [{'socket': 0, 'stock': 'B', 'share': '1'}])

    def test_retry_replays_booked_plan_even_after_evidence_changes(self):
        self.four_stocks()
        self.shards([CALIBRATION[:2], CALIBRATION[2:]])
        self.call('seal')
        original = self.auto()
        # Post-seal revisions never enter the sealed window, but even a lookup
        # that would now prefer another blend must not rewrite the pinned plan.
        self.assertEqual(self.auto(), original)
        self.fails('conflict', 'prepare', plan='mix',
                   parts=[{'stock': 'C', 'share': '1/3'}, {'stock': 'D', 'share': '2/3'}],
                   target={'first': 2, 'second': 2})

    def test_priority_prefers_finer_order_quantum(self):
        from fractions import Fraction
        target = Signal(Fraction(2), Fraction(2))
        signals = {
            'A': Signal(Fraction(0), Fraction(0)),
            'B': Signal(Fraction(4), Fraction(4)),
            'C': Signal(Fraction(0), Fraction(6)),
            'D': Signal(Fraction(3), Fraction(0)),
        }
        ranked = candidates(target, signals)
        # A/B = 1/2 + 1/2 has quantum 2; C/D would need 1/3 + 2/3 (quantum 3).
        self.assertEqual(ranked[0].stocks, ('A', 'B'))
        self.assertEqual(ranked[0].shares, (Fraction(1, 2), Fraction(1, 2)))
        self.assertEqual(
            {(candidate.stocks, candidate.shares) for candidate in ranked},
            {
                (('A', 'B'), (Fraction(1, 2), Fraction(1, 2))),
                (('C', 'D'), (Fraction(1, 3), Fraction(2, 3))),
            },
        )


class TestReindexContinuation(AutoRecipeCase):
    def prepare_acceptance(self):
        self.four_stocks()
        self.shards([CALIBRATION[:2], CALIBRATION[2:]])
        self.call('seal')
        return self.auto()

    def test_swap_between_deliveries_keeps_readings_stock_and_receipts(self):
        self.prepare_acceptance()
        first = self.call('dispense', plan='mix', request='first', volume=6)
        inventory = self.call('inventory')
        meter = self.call('reindex', version=0, dials=[
            {'socket': 0, 'tick': 2}, {'socket': 1, 'tick': 1},
        ])
        # The real reading stays put; it now sits between marks of the new dial.
        self.assertEqual(meter['positions'], [3, 3])
        self.assertEqual(meter['at_mark'], [False, True])
        self.assertEqual(meter['version'], 1)
        self.assertEqual(self.call('inventory'), inventory)
        self.assertEqual(self.call('receipts', plan='mix')['receipts'], [first])
        continued = self.call('dispense', plan='mix', request='second', volume=6)
        self.assertEqual(continued['dial_version'], 1)
        self.assertEqual(
            [(leg['start'], leg['stop']) for leg in continued['strokes']],
            [(3, 6), (3, 6)],
        )
        self.assertTrue(self.call('verify')['ok'])

    def test_off_mark_request_changes_nothing(self):
        self.prepare_acceptance()
        self.call('dispense', plan='mix', request='first', volume=6)
        self.call('reindex', version=0, dials=[
            {'socket': 0, 'tick': 2}, {'socket': 1, 'tick': 1},
        ])
        self.call('dispense', plan='mix', request='second', volume=6)
        before = self.call('inventory')
        meter = self.call('meter')
        receipts = self.call('receipts', plan='mix')
        # 2 units => 1 per head, so head 0 would stop at 7, off the tick-2 marks.
        self.fails('detent', 'dispense', plan='mix', request='two', volume=2)
        self.assertEqual(self.call('inventory'), before)
        self.assertEqual(self.call('meter'), meter)
        self.assertEqual(self.call('receipts', plan='mix'), receipts)
        # 12 units => 6 per head, which still lands on the tick-2 marks.
        large = self.call('dispense', plan='mix', request='twelve', volume=12)
        self.assertEqual(
            [(leg['start'], leg['stop']) for leg in large['strokes']],
            [(6, 12), (6, 12)],
        )
        self.assertTrue(self.call('verify')['ok'])

    def test_reopen_ledger_replays_old_receipt_and_continues_on_new_dial(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'bench.sqlite3'
            with connect(path) as db:
                def call(op, **body):
                    return run(db, op, {'lab': 'main', **body})

                call('register', name='验收')
                for stock in 'ABCD':
                    call('load', stock=stock, quantity=40)
                call('ingest', group='plate1', slides=list(CALIBRATION[:2]))
                call('ingest', group='plate2', slides=list(CALIBRATION[2:]))
                call('seal')
                call('prepare', plan='mix', target={'first': 2, 'second': 2})
                first = call('dispense', plan='mix', request='first', volume=6)
                call('reindex', version=0, dials=[
                    {'socket': 0, 'tick': 2}, {'socket': 1, 'tick': 1},
                ])
            with connect(path) as db:
                def call(op, **body):
                    return run(db, op, {'lab': 'main', **body})

                # Original request and volume still returns the original receipt.
                self.assertEqual(call('dispense', plan='mix', request='first', volume=6), first)
                meter = call('meter')
                self.assertEqual(meter['version'], 1)
                self.assertEqual(meter['positions'], [3, 3])
                continued = call('dispense', plan='mix', request='second', volume=6)
                self.assertEqual(continued['dial_version'], 1)
                self.assertEqual(
                    [(leg['start'], leg['stop']) for leg in continued['strokes']],
                    [(3, 6), (3, 6)],
                )
                review = call('verify')
                self.assertTrue(review['ok'])
                self.assertEqual(review['draws'], 2)
                self.assertEqual(review['positions'], [6, 6])
                self.assertEqual(call('inventory')['remaining'], 160 - 12)
