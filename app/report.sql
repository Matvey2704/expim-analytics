-- Preaggregate both one-to-many relations to avoid multiplying costs by expenses.
WITH costs AS (
    SELECT a.sale_id, SUM(a.quantity * r.unit_cost) AS cogs
    FROM allocations a JOIN receipts r ON r.id = a.receipt_id
    GROUP BY a.sale_id
), fees AS (
    SELECT sale_id,
           SUM(amount) AS expenses,
           SUM(CASE WHEN category = 'commission' THEN amount ELSE 0 END) AS commission,
           SUM(CASE WHEN category = 'logistics' THEN amount ELSE 0 END) AS logistics,
           SUM(CASE WHEN category = 'advertising' THEN amount ELSE 0 END) AS advertising
    FROM expenses GROUP BY sale_id
)
SELECT s.*, p.name AS product, m.name AS marketplace,
       s.quantity * s.unit_price AS revenue,
       COALESCE(c.cogs, 0) AS cogs, COALESCE(f.expenses, 0) AS expenses,
       COALESCE(f.commission, 0) AS commission,
       COALESCE(f.logistics, 0) AS logistics,
       COALESCE(f.advertising, 0) AS advertising,
       s.quantity * s.unit_price - COALESCE(c.cogs, 0) - COALESCE(f.expenses, 0) AS profit
FROM sales s
JOIN products p ON p.id = s.product_id
JOIN marketplaces m ON m.id = s.marketplace_id
LEFT JOIN costs c ON c.sale_id = s.id
LEFT JOIN fees f ON f.sale_id = s.id
WHERE s.date BETWEEN :start AND :end
ORDER BY s.date DESC, s.id DESC;
