from tests import LabCase, slide


class TestSampling(LabCase):
    def test_replay_tray_retains_digest(self):
        self.load()
        request = {'group': 'G', 'slides': [slide('w', 'A', 1, 2)]}
        old = self.call('ingest', **request)
        replay = self.call('ingest', **request)
        self.assertFalse(old['replayed'])
        self.assertTrue(replay['replayed'])
        self.assertEqual(old['sha256'], replay['sha256'])
        self.fails('conflict', 'ingest', group='G', slides=[slide('w', 'A', 1, 3)])

    def test_duplicate_revision_acts_once_across_trays(self):
        self.load()
        rows = [slide('w', 'A', 2, -1, 5)]
        self.call('ingest', group='a', slides=rows)
        self.call('ingest', group='b', slides=rows)
        [stock] = self.call('panel')['cartridges']
        self.assertEqual(stock['weight'], 5)
        self.assertEqual(stock['samples'], 1)
        self.assertEqual(self.call('evidence')['total'], 1)

    def test_late_old_revision_does_not_reactivate_mask(self):
        self.load()
        self.call('ingest', group='new', slides=[slide('w', 'A', 9, 9, 0, revision=2, active=False)])
        self.call('ingest', group='old', slides=[slide('w', 'A', 9, 9, 5)])
        [row] = self.call('evidence')['slides']
        self.assertEqual(row['revision'], 2)
        self.assertFalse(row['active'])
        self.assertEqual(self.call('panel')['cartridges'], [])
        self.fails('conflict', 'seal')

    def test_conflicting_witness_rolls_back_whole_tray(self):
        self.load()
        self.call('ingest', group='start', slides=[slide('w', 'A', 2, 8)])
        self.fails('conflict', 'ingest', group='next', slides=[slide('new', 'A', 2, 9), slide('w', 'A', 2, 9)])
        self.assertEqual(self.call('evidence')['total'], 1)
        retry = self.call('ingest', group='next', slides=[slide('new', 'A', 2, 9)])
        self.assertFalse(retry['replayed'])

    def test_window_accepts_retry_after_seal_only(self):
        self.load()
        incoming = {'group': 'north', 'slides': [slide('a', 'A', 1, 1)]}
        self.call('ingest', **incoming)
        self.call('seal')
        self.assertTrue(self.call('ingest', **incoming)['replayed'])
        self.fails('conflict', 'ingest', group='fresh', slides=incoming['slides'])
        self.assertEqual(self.call('seal')['witnesses'], 1)

    def test_bad_weight_and_unloaded_cartridge(self):
        self.load()
        self.fails('input', 'ingest', group='g', slides=[slide('a', 'A', 0, 0, 0)])
        self.fails('missing', 'ingest', group='g', slides=[slide('a', 'B2', 0, 0)])
        self.assertEqual(self.call('evidence')['total'], 0)

    def test_evidence_page_follows_selection_order(self):
        self.load()
        self.call('ingest', group='mix', slides=[slide('b', 'B', 1, 1), slide('a', 'A', 1, 1)])
        first = self.call('evidence', limit=1)
        self.assertEqual(first['slides'][0]['stock'], 'A')
        second = self.call('evidence', start=first['next'], limit=1)
        self.assertEqual(second['slides'][0]['stock'], 'B')
        self.assertIsNone(second['next'])

    def test_same_batch_conflicting_duplicate_leaves_no_header(self):
        self.load()
        self.fails('conflict', 'ingest', group='g', slides=[slide('s', 'A', 1, 4), slide('s', 'B', 1, 4)])
        self.assertEqual(self.call('evidence')['total'], 0)
        completed = self.call('ingest', group='g', slides=[slide('s', 'A', 1, 4)])
        self.assertFalse(completed['replayed'])
        [row] = self.call('evidence')['slides']
        self.assertEqual(row['stock'], 'A')

    def test_higher_active_revision_replaces_stock_association(self):
        self.load()
        first = slide('moving', 'A', 3, 9, weight=2, revision=2)
        replacement = slide('moving', 'B', 1, 17, weight=4, revision=3)
        self.call('ingest', group='late', slides=[replacement])
        self.call('ingest', group='old', slides=[first])
        self.call('seal')
        [chosen] = self.call('evidence')['slides']
        self.assertEqual(chosen, replacement)
        [observed] = self.call('panel')['cartridges']
        self.assertEqual(observed['stock'], 'B')
        self.assertEqual(observed['center'], {'first':'1', 'second':'17'})
        self.assertEqual(observed['weight'], 4)
