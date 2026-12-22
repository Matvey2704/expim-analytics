"""FIFO works on the full history; all money is stored in integer kopecks."""
from datetime import date
from decimal import Decimal, InvalidOperation


class ValidationError(ValueError):
    pass


def valid_date(value):
    try:
        return date.fromisoformat(value).isoformat()
    except (ValueError, TypeError):
        raise ValidationError('Укажите корректную дату.')


def money(value):
    try:
        amount = Decimal(str(value)) * 100
        if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value() or amount > 10**12:
            raise ValueError()
        return int(amount)
    except (ValueError, InvalidOperation):
        raise ValidationError('Цена и расходы должны быть неотрицательными числами с точностью до копейки.')


def recalculate(db):
    """Caller owns transaction. Same-day receipts precede sales; IDs break ties."""
    db.execute('DELETE FROM allocations')
    for product in db.execute('SELECT id, name FROM products').fetchall():
        batches = [dict(row, remaining=row['quantity']) for row in db.execute(
            'SELECT * FROM receipts WHERE product_id = ? ORDER BY date, id', (product['id'],))]
        for sale in db.execute('SELECT * FROM sales WHERE product_id = ? ORDER BY date, id', (product['id'],)).fetchall():
            needed = sale['quantity']
            for batch in batches:
                if batch['date'] > sale['date']:
                    break
                take = min(needed, batch['remaining'])
                if take:
                    db.execute('INSERT INTO allocations VALUES (?, ?, ?)', (sale['id'], batch['id'], take))
                    batch['remaining'] -= take
                    needed -= take
                if not needed:
                    break
            if needed:
                raise ValidationError(f"Недостаточно товара «{product['name']}» для продажи {sale['date']}: не хватает {needed} шт. Проверьте поступления и дату.")


def add_operation(db, kind, payload):
    if kind not in ('receipts', 'sales'):
        raise ValidationError('Неизвестный тип операции.')
    operation_date = valid_date(payload.get('date'))
    quantity = payload.get('quantity')
    if type(quantity) is not int or not 1 <= quantity <= 1000000:
        raise ValidationError('Количество должно быть целым числом от 1 до 1 000 000.')
    product_id = payload.get('product_id')
    if type(product_id) is not int or not db.execute('SELECT 1 FROM products WHERE id = ?', (product_id,)).fetchone():
        raise ValidationError('Выберите товар из справочника.')
    price = money(payload.get('price'))
    with db:
        if kind == 'receipts':
            db.execute('INSERT INTO receipts(product_id,date,quantity,unit_cost) VALUES (?,?,?,?)',
                       (product_id, operation_date, quantity, price))
        else:
            market = payload.get('marketplace_id')
            if not isinstance(market, str) or not db.execute('SELECT 1 FROM marketplaces WHERE id = ?', (market,)).fetchone():
                raise ValidationError('Выберите маркетплейс.')
            sale_id = db.execute('INSERT INTO sales(product_id,marketplace_id,date,quantity,unit_price) VALUES (?,?,?,?,?)',
                                 (product_id, market, operation_date, quantity, price)).lastrowid
            for category in ('commission', 'logistics', 'advertising'):
                db.execute('INSERT INTO expenses(sale_id,category,amount) VALUES (?,?,?)',
                           (sale_id, category, money(payload.get(category, 0))))
        recalculate(db)
