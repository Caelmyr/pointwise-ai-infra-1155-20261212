from tests import LabCase, slide


class TestContrast(LabCase):
    def test_weighted_centers_do_not_average_shard_centers(self):
        self.load()
        self.call('ingest', group='little', slides=[slide('a', 'A', 4, 0, 1)])
        self.call('ingest', group='long', slides=[slide('b', 'A', 0, 4, 3)])
        result = self.call('panel')['cartridges'][0]
        self.assertEqual(result['center'], {'first': '1', 'second': '3'})
        partial = self.call('panel', group='little')['cartridges'][0]
        self.assertEqual(partial['center'], {'first': '4', 'second': '0'})
        self.assertEqual(result['weight'], 4)

    def test_microbatches_and_whole_are_exactly_equal(self):
        items = [slide('s', 'A', 9, -7, 5), slide('z', 'A', -3, 6, 2), slide('s', 'A', 9, -7, 5)]
        self.load()
        self.call('register', lab='whole', name='合并')
        self.call('load', lab='whole', stock='A', quantity=10)
        for i, item in enumerate(reversed(items)):
            self.call('ingest', group=f'P{i}', slides=[item])
        self.call('ingest', lab='whole', group='t', slides=items)
        left = self.call('panel')['cartridges']
        right = self.call('panel', lab='whole')['cartridges']
        self.assertEqual(left, right)
        self.assertEqual(left[0]['center'], {'first': '39/7', 'second': '-23/7'})

    def test_signed_large_products_remain_exact(self):
        self.load()
        self.call('ingest', group='g', slides=[
            slide('p', 'A', 100000000, -100000000, 1000000),
            slide('m', 'A', -100000000, 100000000, 999999),
        ])
        [profile] = self.call('panel')['cartridges']
        self.assertEqual(profile['center'], {'first': '100000000/1999999', 'second': '-100000000/1999999'})

    def test_project_exact_agreement_checks_both_channels(self):
        self.calibrated()
        self.assertTrue(self.call('project', stock='B', target={'first': '8/2', 'second': '12/3'})['matches'])
        self.assertFalse(self.call('project', stock='B', target={'first': 4, 'second': 5})['matches'])
        self.fails('input', 'project', stock='B', target={'first': 4.0, 'second': 4})

    def test_project_excludes_uncalibrated_cartridge(self):
        self.load()
        self.call('ingest', group='g', slides=[slide('w', 'A', 9, 8, active=False)])
        self.fails('eligibility', 'project', stock='A', target={'first': 9, 'second': 8})
        self.assertEqual(self.call('panel')['excluded'], 1)

    def test_unknown_group_is_not_empty_evidence(self):
        self.fails('missing', 'panel', group='gone')
        self.assertEqual(self.call('panel')['cartridges'], [])

    def test_bounds_reflect_active_calibration_evidence_only(self):
        self.load()
        self.call('ingest', group='G', slides=[
            slide('b', 'A', 10000, 10000, active=False),
            slide('a', 'A', -3, 2),
            slide('x', 'A', 7, -4),
        ])
        [row] = self.call('panel')['cartridges']
        self.assertEqual(row['observed_bounds'], {'first': [-3, 7], 'second': [-4, 2]})
        self.assertEqual(row['weighted'], {'first': 4, 'second': -2})
        self.assertEqual(row['center'], {'first': '2', 'second': '-1'})

    def test_signed_difference_is_reported_in_channel_coordinates(self):
        self.calibrated()
        result = self.call('project', stock='A', target={'first': '1/2', 'second': '-1/7'})
        self.assertEqual(result['observed'], {'first': '0', 'second': '0'})
        self.assertEqual(result['difference'], {'first': '-1/2', 'second': '1/7'})
        self.assertFalse(result['matches'])
        self.assertEqual(self.call('panel')['cartridges'][0]['weight'], 3)
