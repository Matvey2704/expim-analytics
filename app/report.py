from app.db import ROOT
from app.domain import ValidationError, valid_date

FIELDS = ('quantity', 'revenue', 'cogs', 'expenses', 'profit', 'commission', 'logistics', 'advertising')


def totals(rows):
    result = {key: sum(row[key] for row in rows) for key in FIELDS}
    result['margin'] = round(result['profit'] / result['revenue'] * 100, 2) if result['revenue'] else None
    return result


def grouped(rows, key):
    return [dict(name=name, **totals([r for r in rows if r[key] == name])) for name in sorted({r[key] for r in rows})]


def report(db, start, end):
    start, end = valid_date(start), valid_date(end)
    if start > end:
        raise ValidationError('Начало периода не может быть позже окончания.')
    sales = [dict(r) for r in db.execute((ROOT / 'app/report.sql').read_text(), {'start': start, 'end': end})]
    for sale in sales:
        sale['batches'] = [dict(r) for r in db.execute('''
            SELECT r.id, r.date, a.quantity, r.unit_cost, a.quantity*r.unit_cost AS cost
            FROM allocations a JOIN receipts r ON r.id=a.receipt_id
            WHERE a.sale_id=? ORDER BY r.date, r.id''', (sale['id'],))]
    # Only sales up to end reduce the inventory at the selected point in time.
    inventory = [dict(r) for r in db.execute('''
        SELECT p.name AS product, r.id, r.date, r.unit_cost,
               r.quantity-COALESCE(u.used,0) AS quantity,
               (r.quantity-COALESCE(u.used,0))*r.unit_cost AS value
        FROM receipts r JOIN products p ON p.id=r.product_id
        LEFT JOIN (
            SELECT a.receipt_id, SUM(a.quantity) AS used FROM allocations a
            JOIN sales s ON s.id=a.sale_id WHERE s.date<=? GROUP BY a.receipt_id
        ) u ON u.receipt_id=r.id
        WHERE r.date<=? AND r.quantity>COALESCE(u.used,0)
        ORDER BY p.name,r.date,r.id''', (end, end))]
    receipts = [dict(r) for r in db.execute('''
        SELECT r.*, p.name AS product, r.quantity*r.unit_cost AS value
        FROM receipts r JOIN products p ON p.id=r.product_id
        WHERE r.date BETWEEN ? AND ? ORDER BY r.date DESC,r.id DESC''', (start, end))]
    return {'totals': dict(totals(sales), stock_value=sum(r['value'] for r in inventory)),
            'sales': sales, 'receipts': receipts, 'inventory': inventory,
            'products': grouped(sales, 'product'), 'marketplaces': grouped(sales, 'marketplace'),
            'catalog': [dict(r) for r in db.execute('SELECT * FROM products')],
            'period': {'start': start, 'end': end}}
