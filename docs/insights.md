# Insights & Recommendations

All figures computed by `python/03_analysis_and_charts.py` from the cleaned data (`docs/kpis.json`).

## 1. Spending runs ~12% above the planned budget

Net spend was ₹429,530 over 12 months, an average of ₹35,794/month against a ₹32,000 monthly budget (+11.9%). 5 months exceeded the total budget: 2026-01, 2026-03, 2026-05, 2026-08, 2026-10. The peak was Aug-2026 at ₹91,409.

![chart](../charts/01_monthly_trend.png)

## 2. Much of the 'overspending' is rent timing and one-off purchases, not habit

Rent was paid on the last day of the month on 2026-01-31, 2026-05-31, 2026-08-31, so the next month's rent landed in the earlier month. That inflates Jan/May/Aug and leaves Feb/Jun/Sep unusually low (~₹19.5-19.8k). Add the four flagged one-offs (₹79,147, 18.4% of spend) and the underlying run-rate is **₹29,199/month**, below budget. Only 2026-10 (₹32,913) stays over once both effects are removed.

![chart](../charts/07_cumulative.png)

## 3. One laptop makes Shopping look like the problem category

Shopping is 19.5% of spend, but the ₹52,000 laptop alone is 62.0% of it. Excluding flagged one-offs Shopping averages ₹2,372/month - inside its ₹3,000 budget.

![chart](../charts/02_category_donut.png)

## 4. Food & Dining is the one genuinely recurring overrun

It averages ₹4,773/month vs a ₹4,500 budget (106%) and breaches in 9 of 12 months. Swiggy + Zomato make up 42.3% of food spend - the controllable part.

![chart](../charts/04_breaches_by_category.png)

## 5. Budget health overall

Of 144 month-category budgets, **26 breached** and **52 hit the 80% warning**. Three of the breaches are the rent-timing artefact (23 genuine). Transport sits in the 80-100% warning band all 12 months (average 88% of budget). Health (68%) and Subscriptions (64%) have unused room.

![chart](../charts/03_budget_heatmap.png)

## 6. Weekends are not a spending problem

Weekends hold 31.4% of variable spend (2 of 7 days = 28.6%) and the average ticket is almost identical (₹358 weekday vs ₹351 weekend).

![chart](../charts/05_weekday.png)

## 7. Payment habits and refunds

UPI carries 56.7% of spend, cards 25.2%, net banking 9.1%, cash 8.4%. Refunds total ₹5,479 (1.26% of gross) across Food (11), Groceries (5) and Shopping (2). Fixed costs (rent, utilities, subscriptions) are 29.7% of spend.

![chart](../charts/08_payment_mode.png)

## Recommendations

1. Track rent against its **due month** (or add a `due_month` field) so month-end payments do not distort the monthly view.
2. Create a separate **planned large purchases** line: one-offs were ₹79,147 in 12 months, so a sinking fund of about ₹6,596/month would absorb them.
3. Either raise the Food & Dining budget to roughly ₹5,000 or cap delivery-app orders; today's ₹4,500 is breached 9 months in 12 either way.
4. Move spare headroom (Health ~₹320/month, Subscriptions ~₹180/month) towards Food & Transport.