import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / 'data' / 'expim.sqlite3'


def connect(path=DEFAULT_DB):
    if str(path) != ':memory:':
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def initialize(db):
    db.executescript((ROOT / 'app/schema.sql').read_text())
    with db:
        db.executemany('INSERT OR IGNORE INTO products VALUES (?, ?)', [(1, 'Товар А'), (2, 'Товар Б')])
        db.executemany('INSERT OR IGNORE INTO marketplaces VALUES (?, ?)', [('ozon', 'Ozon'), ('wb', 'Wildberries')])
        if not db.execute('SELECT 1 FROM receipts LIMIT 1').fetchone():
            db.executemany('INSERT INTO receipts VALUES (?, ?, ?, ?, ?)', [
                (1, 1, '2026-12-01', 1, 80000), (2, 1, '2026-12-03', 3, 100000),
                (3, 2, '2026-12-04', 5, 60000)])
            db.executemany('INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?)', [
                (1, 1, 'ozon', '2026-12-05', 2, 150000),
                (2, 1, 'wb', '2026-12-06', 1, 150000),
                (3, 2, 'ozon', '2026-12-07', 2, 120000)])
            for sale_id, amounts in [(1, (30000, 10000, 15000)), (2, (15000, 5000, 10000)), (3, (24000, 12000, 8000))]:
                db.executemany('INSERT INTO expenses(sale_id, category, amount) VALUES (?, ?, ?)',
                               [(sale_id, category, amount) for category, amount in zip(
                                   ('commission', 'logistics', 'advertising'), amounts)])
        from app.domain import recalculate
        recalculate(db)
