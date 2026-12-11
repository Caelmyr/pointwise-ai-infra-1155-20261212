from tests import LabCase, slide


class TestStock(LabCase):
    def test_registration_id_same_name_only(self):
        self.assertEqual(self.call('register', name='双通道')['lab'], 'main')
        self.fails('conflict', 'register', name='其它')
        self.assertEqual([row['action'] for row in self.call('events')['events']], ['register'])

    def test_cartridge_retry_preserves_spent_amount(self):
        self.calibrated()
        self.plan()
        self.draw()
        result = self.call('load', stock='A', quantity=30)
        self.assertEqual(result['withdrawn'], 3)
        self.assertEqual(result['remaining'], 27)
        self.fails('conflict', 'load', stock='A', quantity=31)

    def test_inventory_separates_lots_and_orders_serial(self):
        self.call('load', stock='B', quantity=40)
        self.call('register', lab='remote', name='教室')
        self.call('load', lab='remote', stock='B', quantity=2)
        self.call('load', stock='A', quantity=18)
        result = self.call('inventory')
        self.assertEqual([item['stock'] for item in result['cartridges']], ['A', 'B'])
        self.assertEqual(result['remaining'], 58)
        self.assertEqual(self.call('inventory', lab='remote')['remaining'], 2)

    def test_sealed_stock_rejects_new_cartridge(self):
        self.calibrated()
        self.fails('conflict', 'load', stock='C', quantity=1)
        self.assertEqual(len(self.call('inventory')['cartridges']), 2)

    def test_invalid_stock_identity_and_quantity(self):
        for bad in (0, -1, True, 10**7):
            with self.subTest(bad=bad):
                self.fails('input', 'load', stock='A', quantity=bad)
        self.fails('input', 'load', stock='油', quantity=10)
        self.fails('missing', 'load', lab='gone', stock='A', quantity=10)
        self.assertEqual(self.call('inventory')['remaining'], 0)

    def test_stock_capacity_failure_rolls_back_other_socket(self):
        self.calibrated(a=6, b=1)
        self.plan()
        before = self.call('inventory')
        self.fails('capacity', 'dispense', plan='fixed', volume=4, request='short')
        self.assertEqual(self.call('inventory'), before)
        self.assertEqual(self.call('meter')['positions'], [0, 0])
        self.assertEqual(self.call('receipts', plan='fixed')['receipts'], [])
        self.assertTrue(self.call('verify')['ok'])

    def test_duplicate_cartridge_at_capacity_still_replays(self):
        for number in range(32):
            self.call('load', stock=f'S{number}', quantity=3)
        original = self.call('load', stock='S0', quantity=3)
        self.assertEqual(original['remaining'], 3)
        self.fails('capacity', 'load', stock='S32', quantity=3)
        inventory = self.call('inventory')
        self.assertEqual(len(inventory['cartridges']), 32)
        self.assertEqual(inventory['remaining'], 96)

    def test_name_contract_does_not_accept_control_characters(self):
        self.fails('input', 'register', lab='new', name='坏\n行')
        self.fails('input', 'register', lab='new', name='　 ')
        self.fails('missing', 'inventory', lab='new')
        created = self.call('register', lab='new', name='合格校准台')
        self.assertEqual(created['name'], '合格校准台')
