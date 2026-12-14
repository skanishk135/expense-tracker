"""
01_generate_data.py
Generates a realistic, self-generated personal expense dataset (INR) for
Dec-2025 .. Nov-2026 and deliberately injects data-quality defects so the
cleaning pipeline has real work to do.  Seeded -> fully reproducible.

Outputs (data/raw):
    expenses_raw.csv   - messy transaction export
    budgets.csv        - monthly budget limit per category
"""
import random
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

OUT = Path(__file__).resolve().parents[1] / "data" / "raw"
OUT.mkdir(parents=True, exist_ok=True)

START, END = date(2025, 12, 1), date(2026, 11, 30)

# category -> monthly budget (INR)
BUDGET = {
    "Rent": 9000, "Food & Dining": 4500, "Groceries": 3000, "Transport": 2000,
    "Utilities": 1500, "Education": 2500, "Entertainment": 1500,
    "Shopping": 3000, "Health": 1000, "Travel": 2500,
    "Subscriptions": 500, "Miscellaneous": 1000,
}

MERCHANTS = {
    "Food & Dining": ["Swiggy", "Zomato", "College Canteen", "Dominos", "Chai Point", "Haldiram's"],
    "Groceries": ["BigBasket", "Blinkit", "Zepto", "Local Kirana", "DMart"],
    "Transport": ["Uber", "Ola", "Metro Card Recharge", "Rapido", "Auto Rickshaw", "Petrol Pump"],
    "Entertainment": ["PVR Cinemas", "BookMyShow", "Steam Games", "Bowling Arena"],
    "Shopping": ["Amazon", "Flipkart", "Myntra", "Decathlon", "Croma"],
    "Health": ["Apollo Pharmacy", "1mg", "City Clinic", "Cult.fit"],
    "Education": ["Udemy", "Coursera", "Stationery Store", "Xerox Shop", "Book Depot"],
    "Travel": ["IRCTC", "RedBus", "MakeMyTrip", "IndiGo"],
    "Miscellaneous": ["Laundry", "Barber", "Gift Shop", "Mobile Recharge", "ATM Cash Withdrawal"],
}
MODES = ["UPI", "UPI", "UPI", "UPI", "Card", "Cash", "Net Banking"]

# month-specific multipliers => some months breach budget (festive/travel)
SEASON = {
    (2025, 12): {"Travel": 2.0, "Shopping": 1.4, "Entertainment": 1.3},
    (2026, 1): {"Travel": 0.6},
    (2026, 3): {"Education": 1.5},
    (2026, 5): {"Travel": 1.5, "Food & Dining": 1.2},
    (2026, 8): {"Shopping": 1.3},
    (2026, 9): {"Education": 1.4},
    (2026, 10): {"Shopping": 1.6, "Food & Dining": 1.25, "Travel": 1.8},
    (2026, 11): {"Shopping": 1.9, "Entertainment": 1.4, "Food & Dining": 1.15},
}

rows = []
tid = 0

def add(d, cat, merchant, desc, amt, mode, ttype="EXPENSE"):
    global tid
    tid += 1
    rows.append(dict(txn_id=f"T{tid:06d}", txn_date=d, description=desc,
                     category=cat, amount=round(float(amt), 2),
                     payment_mode=mode, txn_type=ttype, merchant=merchant))

def month_iter():
    y, m = START.year, START.month
    while (y, m) <= (END.year, END.month):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1

def days_in(y, m):
    nxt = date(y + (m == 12), (m % 12) + 1, 1)
    return (nxt - date(y, m, 1)).days

for y, m in month_iter():
    n = days_in(y, m)
    mult = SEASON.get((y, m), {})
    # --- fixed items
    rent_day = date(y, m, 1)
    # in 3 months rent is paid on the last day of the previous month (month-end boundary test)
    if (y, m) in [(2026, 2), (2026, 6), (2026, 9)]:
        rent_day = rent_day - timedelta(days=1)
    if rent_day >= START:
        add(rent_day, "Rent", "PG Owner", "Monthly PG rent", 9000, "UPI")
    add(date(y, m, 5), "Subscriptions", "Netflix", "Netflix subscription", 199, "Card")
    add(date(y, m, 7), "Subscriptions", "Spotify", "Spotify Premium", 119, "Card")
    add(date(y, m, 10), "Utilities", "Airtel", "Mobile + broadband bill", 649, "UPI")
    add(date(y, m, 12), "Utilities", "Electricity Board", "Electricity bill",
        int(np.random.randint(450, 900)), "Net Banking")
    # --- variable items
    def spread(cat, base_total, count, lo=0.4, hi=1.8):
        total = base_total * mult.get(cat, 1.0) * np.random.uniform(0.85, 1.12)
        w = np.random.uniform(lo, hi, count); w = w / w.sum() * total
        for amt in w:
            d = date(y, m, int(np.random.randint(1, n + 1)))
            mer = random.choice(MERCHANTS[cat])
            add(d, cat, mer, f"{mer} - {cat.lower()}", max(20, amt), random.choice(MODES))
    spread("Food & Dining", 4300, int(np.random.randint(16, 24)))
    spread("Groceries", 2800, int(np.random.randint(5, 9)))
    spread("Transport", 1850, int(np.random.randint(8, 14)))
    spread("Entertainment", 1200, int(np.random.randint(2, 5)))
    spread("Shopping", 2400, int(np.random.randint(2, 5)))
    spread("Health", 700, int(np.random.randint(1, 3)))
    spread("Education", 1900, int(np.random.randint(2, 4)))
    spread("Travel", 1800, int(np.random.randint(1, 3)))
    spread("Miscellaneous", 850, int(np.random.randint(3, 6)))
    # month-end boundary transactions (30th/31st/1st edge dates)
    last = date(y, m, n)
    add(last, "Food & Dining", "Zomato", "Zomato - late night order", 312.0, "UPI")
    add(last, "Groceries", "Blinkit", "Blinkit - month end top up", 268.0, "UPI")
    if (y, m) != (END.year, END.month):
        nxt_first = last + timedelta(days=1)
        add(nxt_first, "Food & Dining", "Swiggy", "Swiggy - 1st of month", 289.0, "UPI")

# genuine one-off large purchases (outliers that must be KEPT but flagged)
add(date(2026, 8, 14), "Shopping", "Croma", "Laptop - Croma", 52000, "Card")
add(date(2026, 10, 18), "Travel", "IndiGo", "Flight home - Diwali", 14800, "Card")
add(date(2026, 3, 9), "Education", "Coursera", "Data analytics certification", 8999, "Card")

# genuinely unresolvable uncategorised spends (no usable merchant) -> must stay 'Uncategorised'
for d_, a_ in [(date(2026,1,17),350),(date(2026,4,3),180),(date(2026,6,22),520),(date(2026,9,9),240),(date(2026,11,2),410),(date(2026,11,21),150)]:
    add(d_, "Uncategorised", "Cash Payment", "Misc cash payment", a_, "Cash")

df = pd.DataFrame(rows)
df = df[(df.txn_date >= START) & (df.txn_date <= END)].copy()

# --- refunds (negative amounts) : ~2.5% of shopping/food/travel txns, matched to an original
cand = df[df.category.isin(["Shopping", "Food & Dining", "Travel", "Groceries"])
          & (df.amount < 3000)].sample(18, random_state=SEED)
ref_rows = []
for _, r in cand.iterrows():
    rd = r.txn_date + timedelta(days=int(np.random.randint(2, 9)))
    if rd > END: rd = END
    full = random.random() < 0.7
    amt = r.amount if full else round(r.amount * 0.5, 2)
    tid += 1
    ref_rows.append(dict(txn_id=f"T{tid:06d}", txn_date=rd, description=f"Refund: {r.description}",
                         category=r.category, amount=-amt, payment_mode=r.payment_mode,
                         txn_type="REFUND", merchant=r.merchant))
df = pd.concat([df, pd.DataFrame(ref_rows)], ignore_index=True)
df = df.sort_values(["txn_date", "txn_id"]).reset_index(drop=True)

# keep the pre-defect 'truth' so the pipeline can be validated independently
(Path(__file__).resolve().parents[1] / "tests").mkdir(exist_ok=True)
df.to_csv(Path(__file__).resolve().parents[1] / "tests" / "ground_truth.csv", index=False)

# =====================  INJECT DATA-QUALITY DEFECTS  =====================
raw = df.copy()
raw["txn_date"] = raw["txn_date"].astype(object)
raw["amount"] = raw["amount"].astype(object)
n = len(raw)
rng = np.random.RandomState(SEED)

# 1) mixed date formats
fmt_idx = rng.choice(n, int(n * 0.30), replace=False)
for i in fmt_idx:
    d = raw.at[i, "txn_date"]
    f = rng.choice(["%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%Y/%m/%d"])
    raw.at[i, "txn_date"] = d.strftime(f)
for i in raw.index.difference(fmt_idx):
    raw.at[i, "txn_date"] = raw.at[i, "txn_date"].strftime("%Y-%m-%d")

# 2) uncategorised (blank / NaN / 'Uncategorised')
u_idx = rng.choice(raw[raw.txn_type == "EXPENSE"].index, int(n * 0.045), replace=False)
for k, i in enumerate(u_idx):
    raw.at[i, "category"] = [None, "", "Uncategorised", "  "][k % 4]

# 3) category case / whitespace / typos
c_idx = rng.choice(raw.index.difference(u_idx), int(n * 0.05), replace=False)
typo = {"Groceries": "Grocries", "Transport": "Transprt", "Food & Dining": "food & dining",
        "Shopping": " SHOPPING ", "Entertainment": "entertainment", "Health": "Health "}
for i in c_idx:
    c = raw.at[i, "category"]
    raw.at[i, "category"] = typo.get(c, str(c).upper())

# 4) amounts stored as text with currency symbols / commas
a_idx = rng.choice(raw[raw.amount > 0].index, 25, replace=False)
for k, i in enumerate(a_idx):
    v = raw.at[i, "amount"]
    raw.at[i, "amount"] = [f"Rs. {v:,.2f}", f"₹{v:,.0f}", f"{v:,.2f}"][k % 3]

# 5) sign errors: EXPENSE with negative amount
s_idx = rng.choice(raw[(raw.txn_type == "EXPENSE") & (raw.amount.apply(lambda x: isinstance(x, float)))].index, 4, replace=False)
for i in s_idx:
    raw.at[i, "amount"] = -abs(raw.at[i, "amount"])

# 6) missing amounts
m_idx = rng.choice(raw.index, 3, replace=False)
for i in m_idx:
    raw.at[i, "amount"] = None

# 7) missing payment_mode / merchant whitespace
p_idx = rng.choice(raw.index, 12, replace=False)
for i in p_idx:
    raw.at[i, "payment_mode"] = None
w_idx = rng.choice(raw.index, 20, replace=False)
for i in w_idx:
    raw.at[i, "merchant"] = "  " + str(raw.at[i, "merchant"]) + " "

# 8) exact duplicate rows (double-exported)
dups = raw.sample(14, random_state=SEED)
raw = pd.concat([raw, dups], ignore_index=True).sample(frac=1, random_state=SEED).reset_index(drop=True)

raw.to_csv(OUT / "expenses_raw.csv", index=False, encoding="utf-8-sig")

# budgets
brows = []
for y, m in month_iter():
    for c, b in BUDGET.items():
        brows.append(dict(budget_month=f"{y}-{m:02d}-01", category=c, budget_amount=b))
pd.DataFrame(brows).to_csv(OUT / "budgets.csv", index=False)
print(f"raw rows: {len(raw)} | budget rows: {len(brows)}")
