from tests import LabCase

DIALS = [{'socket': 0, 'tick': 2}, {'socket': 1, 'tick': 1}]


class TestBench(LabCase):
    def test_initial_meter_has_no_borrowed_state(self):
        view = self.call('meter')
        self.assertEqual(view['version'], 0)
        self.assertEqual(view['positions'], [0, 0])
        self.assertEqual(view['dials'], [{'socket': 0, 'tick': 1}, {'socket': 1, 'tick': 1}])

    def test_reindex_versions_can_be_read_back(self):
        current = self.call('reindex', version=0, dials=DIALS)
        self.assertEqual(current['version'], 1)
        self.assertEqual(current['dials'], DIALS)
        self.assertEqual(self.call('dial-history', version=0)['dials'][0]['tick'], 1)
        self.assertEqual(self.call('dial-history', version=1)['dials'], DIALS)
        self.fails('missing', 'dial-history', version=2)

    def test_stale_reindex_is_atomic(self):
        self.call('reindex', version=0, dials=DIALS)
        self.fails('conflict', 'reindex', version=0, dials=[{'socket': 0,'tick': 3}, DIALS[1]])
        self.assertEqual(self.call('meter')['dials'], DIALS)
        self.assertEqual(self.call('meter')['version'], 1)

    def test_dial_declaration_order_does_not_change_generation(self):
        first = self.call('reindex', version=0, dials=DIALS)
        self.assertEqual(self.call('reindex', version=1, dials=DIALS[::-1]), first)
        self.fails('input', 'reindex', version=1, dials=[DIALS[0], DIALS[0]])
        self.fails('input', 'reindex', version=1, dials=[{'socket': 0, 'tick': 0}, DIALS[1]])

    def test_reindex_between_deliveries_keeps_real_readings(self):
        self.calibrated()
        self.plan()
        self.draw('before', 6)
        current = self.call('reindex', version=0, dials=DIALS)
        self.assertEqual(current['version'], 1)
        self.assertEqual(current['positions'], [3, 3])
        self.assertEqual(current['at_mark'], [False, True])
        self.assertEqual(current['dials'], DIALS)
        continued = self.call('dispense', plan='fixed', request='after', volume=6)
        self.assertEqual(continued['dial_version'], 1)
        self.assertEqual(
            [(item['start'], item['stop']) for item in continued['strokes']],
            [(3, 6), (3, 6)],
        )
        self.assertTrue(self.call('verify')['ok'])

    def test_station_tick_checks_each_used_socket(self):
        self.calibrated()
        self.plan()
        replacement = [{'socket': 0, 'tick': 1}, {'socket': 1, 'tick': 4}]
        self.call('reindex', version=0, dials=replacement)
        self.fails('detent', 'dispense', plan='fixed', request='a', volume=4)
        initial = self.call('inventory')['remaining']
        self.assertEqual(initial, 60)
        done = self.draw('b', 8)
        self.assertEqual([item['stop'] for item in done['strokes']], [4, 4])
        self.assertEqual(self.call('inventory')['remaining'], initial - 8)

    def test_position_report_uses_per_socket_generation(self):
        self.calibrated()
        self.plan()
        self.call('reindex', version=0, dials=[{'socket': 0,'tick': 3}, {'socket': 1,'tick': 1}])
        done = self.draw(volume=6)
        self.assertEqual(done['dial_version'], 1)
        meter = self.call('meter')
        self.assertEqual(meter['positions'], [3, 3])
        self.assertEqual(meter['at_mark'], [True, True])
        self.assertEqual(self.call('dial-history', version=1)['dials'], meter['dials'])

    def test_each_batch_has_separate_dial_generations(self):
        self.call('register', lab='side', name='旁台')
        first = self.call('reindex', version=0, dials=DIALS)
        second = self.call('meter', lab='side')
        self.assertEqual(first['version'], 1)
        self.assertEqual(second['version'], 0)
        self.assertNotEqual(first['dials'], second['dials'])
        self.assertEqual(second['positions'], [0, 0])
