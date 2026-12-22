import unittest
from app.db import connect, initialize
from app.domain import ValidationError, add_operation
from app.report import report


class BusinessTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(':memory:')
        initialize(self.db)
        self.addCleanup(self.db.close)

    def snapshot(self, start='2026-12-01', end='2026-12-31'):
        return report(self.db, start, end)

    def test_seed_fifo_profit_and_inventory(self):
        result = self.snapshot()
        totals = result['totals']
        for field, expected in {'revenue': 690000, 'cogs': 400000, 'expenses': 129000,
                                'profit': 161000, 'stock_value': 280000}.items():
            self.assertEqual(totals[field], expected, field)
        sale = next(s for s in result['sales'] if s['id'] == 1)
        self.assertEqual([(b['quantity'], b['unit_cost']) for b in sale['batches']], [(1, 80000), (1, 100000)])
        self.assertEqual({m['name']: m['profit'] for m in result['marketplaces']}, {'Ozon': 141000, 'Wildberries': 20000})

    def test_period_preserves_history_and_inventory_as_of_end(self):
        result = self.snapshot('2026-12-06', '2026-12-06')
        self.assertEqual(result['totals']['cogs'], 100000)
        self.assertEqual(result['totals']['profit'], 20000)
        self.assertEqual(result['totals']['stock_value'], 400000)
        self.assertEqual(result['receipts'], [])
        empty = self.snapshot('2026-11-01', '2026-11-30')
        self.assertEqual(empty['totals']['stock_value'], 0)
        self.assertIsNone(empty['totals']['margin'])

    def test_backdated_replay_sale_and_atomic_rejection(self):
        add_operation(self.db, 'receipts', {'date':'2026-12-02', 'product_id':1, 'quantity':1, 'price':'900'})
        self.assertEqual(self.snapshot()['totals']['cogs'], 390000)
        add_operation(self.db, 'sales', {'date':'2026-12-08', 'product_id':1, 'quantity':2,
                                       'price':'1500', 'marketplace_id':'ozon'})
        self.assertEqual(self.snapshot()['totals']['profit'], 271000)
        before = self.snapshot()
        with self.assertRaises(ValidationError):
            add_operation(self.db, 'sales', {'date':'2026-12-02', 'product_id':1, 'quantity':2,
                                           'price':'1500', 'marketplace_id':'ozon'})
        self.assertEqual(self.snapshot(), before)
        for price in ('NaN', '-1', '1.001'):
            with self.assertRaises(ValidationError):
                add_operation(self.db, 'receipts', {'date':'2026-12-01', 'product_id':1, 'quantity':1, 'price':price})
        self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
