"""Trains a model of how much of its new price a used phone keeps, and compares it with a simple curve.

Data: Kaggle "Used Phones & Tablets Pricing Dataset" (ahsan81/used-handheld-device-data, CC0), 3,454 devices.
Target: retention = used price / new price. A ratio has no currency, so it can be applied to a launch
price in any country. The data has NO condition columns, so condition is handled by the app's rules.

Run from the repo root:  ml/.venv/bin/python ml/pricing/train_retention.py
Writes ml/pricing/results.json and, if the model beats the curve, backend/app/retention_model.json
(a small lookup table, so the backend needs no ML library).
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold, cross_val_predict

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data" / "pricing" / "used_device_data.csv"
RULES = json.loads((ROOT / "backend" / "app" / "pricing_rules.json").read_text())["retention_by_year"]
FEATURES = ["device_brand", "os", "days_used", "internal_memory", "ram", "is_5g"]
MIN_BRAND_ROWS = 100  # brands with fewer rows (Apple has 39) are not exported: too little data to trust

df = pd.read_csv(DATA)
df["retention"] = np.exp(df.normalized_used_price - df.normalized_new_price)  # prices are stored as logs
df["new_price"] = np.exp(df.normalized_new_price)
df["is_5g"] = (df["5g"] == "yes").astype(int)
for col in ("device_brand", "os"):
    df[col] = df[col].astype("category")
X, y = df[FEATURES], df["retention"]


def curve(tier: str, years: float) -> float:
    """The app's rule-based curve (BankMyCell 2021-22), linear between whole years."""
    c = RULES[tier]
    if years >= len(c) - 1:
        return c[-1] * RULES["yearly_after"] ** (years - (len(c) - 1))
    lo = int(years)
    return c[lo] + (c[lo + 1] - c[lo]) * (years - lo)


def baseline(row) -> float:
    tier = "apple" if row.os == "iOS" else ("android_flagship" if row.new_price >= 400 else "android_budget")
    return curve(tier, row.days_used / 365)


model = HistGradientBoostingRegressor(categorical_features=["device_brand", "os"], max_iter=300, learning_rate=0.05,
                                      max_depth=4, random_state=0)
cv = KFold(n_splits=5, shuffle=True, random_state=0)
pred = cross_val_predict(model, X, y, cv=cv)
base = df.apply(baseline, axis=1)
median = np.full(len(y), y.median())

results = {
    "rows": len(df),
    "target": "retention = used price / new price",
    "validation": "5-fold cross-validation",
    "model": {"name": "HistGradientBoostingRegressor (scikit-learn)", "mae": round(mean_absolute_error(y, pred), 4),
              "r2": round(r2_score(y, pred), 3)},
    "rule_curve": {"name": "BankMyCell curve by brand tier", "mae": round(mean_absolute_error(y, base), 4),
                   "r2": round(r2_score(y, base), 3)},
    "median_only": {"mae": round(mean_absolute_error(y, median), 4)},
    # What a 0.01 error means in money: 1% of the launch price.
    "limits": ["No condition columns: condition is handled by rules, not this model.",
               "Devices were used 91-1,094 days: nothing is known beyond 3 years.",
               "Only 36 iOS rows, and their retention (about 0.35) contradicts market reports that iPhones hold value "
               "best, so Apple is not exported and keeps the rule curve.",
               "Prices are from one market (2021) and normalized."],
}
results["model_beats_curve"] = results["model"]["mae"] < results["rule_curve"]["mae"]
(ROOT / "ml" / "pricing" / "results.json").write_text(json.dumps(results, indent=2) + "\n")
print(json.dumps(results, indent=2))

if results["model_beats_curve"]:
    model.fit(X, y)
    years = [0.25, 0.5, 1, 1.5, 2, 2.5, 3]
    table = {}
    for brand, rows in df.groupby("device_brand", observed=True):
        if len(rows) < MIN_BRAND_ROWS or brand == "Others":
            continue
        grid = pd.DataFrame({
            "device_brand": pd.Categorical([brand] * len(years), categories=df.device_brand.cat.categories),
            "os": pd.Categorical([rows.os.mode()[0]] * len(years), categories=df.os.cat.categories),
            "days_used": [round(y_ * 365) for y_ in years],
            "internal_memory": rows.internal_memory.median(), "ram": rows.ram.median(), "is_5g": 0,
        })
        # A phone does not gain value with age: small rises in the prediction are noise, so they are flattened.
        table[str(brand).lower()] = [round(float(v), 3) for v in np.minimum.accumulate(model.predict(grid[FEATURES]))]
    out = {"_about": "Share of the new price a used phone keeps, by brand and years of use. Made by "
                     "ml/pricing/train_retention.py from the Kaggle CC0 used-device dataset. Do not edit by hand.",
           "years": years, "mae": results["model"]["mae"], "brands": table}
    (ROOT / "backend" / "app" / "retention_model.json").write_text(json.dumps(out, indent=1) + "\n")
    print("exported", len(table), "brands")
