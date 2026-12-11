from tests import LabCase, slide

AB = [{'stock': 'A', 'share': '1/2'}, {'stock': 'B', 'share': '1/2'}]


class TestRecipe(LabCase):
    def test_plan_pins_socket_order_on_retries(self):
        self.calibrated()
        first = self.plan()
        self.assertEqual(self.plan(), first)
        self.assertEqual(first['parts'], [{'socket': i, **part} for i, part in enumerate(AB)])
        self.fails('conflict', 'prepare', plan='fixed', parts=list(reversed(AB)), target={'first': 2, 'second': 2})
        self.assertEqual(self.call('plan', plan='fixed'), first)

    def test_equivalent_fraction_encoding_does_not_rebook(self):
        self.calibrated()
        old = self.plan()
        equivalent = [{'stock': 'A', 'share': '2/4'}, {'stock': 'B', 'share': '6/12'}]
        self.assertEqual(self.plan(equivalent), old)
        events = self.call('events')['events']
        self.assertEqual(sum(item['action'] == 'prepare' for item in events), 1)

    def test_rejects_different_second_channel_with_same_first(self):
        self.calibrated()
        self.fails('profile', 'prepare', plan='fixed', parts=AB, target={'first': 2, 'second': '3/2'})
        self.fails('missing', 'plan', plan='fixed')
        self.assertIsNone(self.call('traveler')['plan'])

    def test_rejects_missing_duplicate_and_excess_shares(self):
        self.calibrated()
        for parts in (AB[:1], [AB[0], AB[0]], AB + [{'stock': 'C', 'share': '1/2'}]):
            self.fails('input', 'prepare', plan='fixed', parts=parts, target={'first': 2, 'second': 2})
        self.fails('missing', 'plan', plan='fixed')

    def test_single_cartridge_is_base_plan(self):
        self.calibrated()
        chosen = self.plan([{'stock': 'B', 'share': 1}], first=4, second=4)
        [assigned] = chosen['parts']
        self.assertEqual(assigned, {'socket': 0, 'stock': 'B', 'share': '1'})
        self.assertEqual(self.draw(volume=3)['strokes'][0]['amount'], 3)
        self.assertEqual(self.call('meter')['positions'], [3, 0])

    def test_window_must_be_sealed_and_both_calibrated(self):
        self.load()
        self.call('ingest', group='a', slides=[slide('x', 'A', 0, 0)])
        body = {'plan': 'fixed', 'parts': AB, 'target': {'first': 2, 'second': 2}}
        self.fails('conflict', 'prepare', **body)
        self.call('seal')
        self.fails('eligibility', 'prepare', **body)

    def test_corrupt_plan_never_slips_into_single_head_operation(self):
        self.calibrated()
        self.plan()
        self.db.execute('DELETE FROM formula_socket WHERE socket=0')
        self.fails('damaged', 'plan', plan='fixed')
        self.fails('damaged', 'dispense', plan='fixed', request='first', volume=5)
        self.assertEqual(self.call('meter')['positions'], [0, 0])
        self.assertEqual(self.call('inventory')['remaining'], 60)

    def test_two_unit_deliverability_does_not_replace_plan_identity(self):
        self.calibrated()
        original = self.plan()
        self.draw(volume=2)
        self.fails('conflict', 'prepare', plan='other', parts=AB, target={'first': 2, 'second': 2})
        self.assertEqual(self.call('plan', plan='fixed'), original)
        self.assertEqual(self.call('meter')['positions'], [1, 1])
        self.assertEqual(self.call('traveler')['dispensed'], 2)
