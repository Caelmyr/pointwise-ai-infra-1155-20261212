import json

from tests import LabCase


class TestReconcile(LabCase):
    def test_empty_traveler_has_neither_plan_nor_draws(self):
        report = self.call('traveler')
        self.assertFalse(report['sampling_sealed'])
        self.assertEqual(report['dispensed'], 0)
        self.assertIsNone(report['plan'])

    def test_verify_counts_real_draws_and_meter_positions(self):
        self.calibrated()
        self.plan()
        self.draw('first', 4)
        self.draw('second', 6)
        review = self.call('verify')
        self.assertTrue(review['ok'])
        self.assertEqual(review['draws'], 2)
        self.assertEqual(review['volume'], 10)
        self.assertEqual(review['positions'], [5, 5])
        self.assertEqual(self.call('traveler')['dispensed'], 10)

    def test_detects_external_stock_mismatch(self):
        self.calibrated()
        self.plan()
        self.draw()
        self.db.execute('UPDATE stock SET remaining=remaining-1 WHERE letter=?', ('B',))
        faults = self.call('verify')['issues']
        self.assertEqual(faults, [{'issue': 'stock-counter', 'stock': 'B'}])
        self.assertEqual(self.call('traveler')['status'], 'inspect')

    def test_detects_changed_physical_position(self):
        self.calibrated()
        self.plan()
        self.draw()
        self.db.execute('UPDATE meter SET position=100 WHERE socket=0')
        faults = self.call('verify')['issues']
        self.assertEqual(faults, [{'issue': 'physical-position', 'actual': [100, 3], 'expected': [3, 3]}])

    def test_detects_historical_receipt_corruption(self):
        self.calibrated()
        self.plan()
        produced = self.draw()
        produced['strokes'][0]['amount'] = 1
        self.db.execute('UPDATE draw SET receipt=?', (json.dumps(produced),))
        codes = {row['issue'] for row in self.call('verify')['issues']}
        self.assertEqual(codes, {'profile-quantity', 'stroke-continuity', 'stock-counter'})

    def test_events_page_separates_writes_from_retries(self):
        self.calibrated()
        self.plan()
        self.draw()
        self.draw()
        start = self.call('events', limit=5)
        end = self.call('events', after=start['next'])
        self.assertEqual([entry['action'] for entry in start['events']], ['register','load','load','ingest','ingest'])
        self.assertEqual([entry['action'] for entry in end['events']], ['seal','prepare','dispense'])
        self.assertIsNone(end['next'])

    def test_impossible_generation_fails_historical_receipt_audit(self):
        self.calibrated()
        self.plan()
        prior = self.draw()
        bad = {**prior, 'dial_version': 200}
        self.db.execute('UPDATE draw SET receipt=?', (json.dumps(bad),))
        result = self.call('verify')
        self.assertEqual(result['issues'], [{'issue': 'receipt-generation', 'request': 'first'}])
        self.assertEqual(result['positions'], [3, 3])
        self.assertEqual(result['volume'], 6)

    def test_historical_receipt_volume_compared_to_commit(self):
        self.calibrated()
        self.plan()
        first = self.draw(volume=12)
        self.db.execute('UPDATE draw SET receipt=?', (json.dumps({**first, 'volume': 2}),))
        result = self.call('verify')
        self.assertFalse(result['ok'])
        self.assertEqual(result['volume'], 12)
        classifications = {row['issue'] for row in result['issues']}
        self.assertEqual(classifications, {'receipt-plan', 'physical-position', 'stock-counter'})

    def test_invalid_json_receipt_distinguishes_pose_and_counter_problems(self):
        self.calibrated()
        self.plan()
        self.draw()
        self.db.execute('UPDATE draw SET receipt=?', ('broken{',))
        report = self.call('verify')
        self.assertFalse(report['ok'])
        self.assertEqual(report['draws'], 1)
        codes = {issue['issue'] for issue in report['issues']}
        self.assertEqual(codes, {'receipt-data', 'physical-position', 'stock-counter'})

    def test_verify_uses_generation_recorded_at_dispense(self):
        self.calibrated()
        self.plan()
        self.call(
            'reindex', version=0,
            dials=[{'socket': 0, 'tick': 2}, {'socket': 1, 'tick': 3}],
        )
        receipt = self.draw(volume=12)
        self.assertEqual(receipt['dial_version'], 1)
        self.assertTrue(self.call('verify')['ok'])
        self.db.execute(
            'UPDATE dial_change SET tick=? WHERE version=1 AND socket=1',
            (4,),
        )
        report = self.call('verify')
        self.assertEqual(report['issues'], [
            {'issue': 'meter-mark', 'request': 'first', 'socket': 1},
        ])
        self.assertEqual(report['positions'], [6, 6])
        self.assertEqual(report['draws'], 1)
