"""Tolerance stack-up math.

The same formulas as tolerance_stackup_analyzer.ipynb, written as functions
that take the table as an input. app.py (the Streamlit screen) calls these.
Nothing in this file draws anything or knows about Streamlit.
"""
import numpy as np
import pandas as pd

REQUIRED = ["feature", "part", "dim_no", "nominal", "plus_tol", "minus_tol", "dist",
            "sign", "ref", "lsl", "usl", "units", "result"]
WHATIF = ["new_nominal", "new_plus_tol", "new_minus_tol"]
NUMBERS = ["nominal", "plus_tol", "minus_tol", "sign", "lsl", "usl"] + WHATIF
MUST_FILL = ["nominal", "plus_tol", "minus_tol", "sign", "lsl", "usl"]
TEXT = ["feature", "part", "dim_no", "dist", "ref", "units", "result"]
N_DRAWS = 100_000
CPK_TARGET = 1.33


# ---------------------------------------------------------------- 1. load and check

def clean(df):
    """Tidy a freshly read CSV so small typing slips don't cause errors.

    - adds the what-if columns if the CSV doesn't have them (they're optional)
    - trims spaces and lower-cases the word columns ("Yes " -> "yes")
    - turns number columns into numbers (anything that isn't a number becomes blank,
      and check_table reports it)
    """
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    for col in WHATIF:
        if col not in df.columns:
            df[col] = np.nan
    for col in ["dist", "ref", "result"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.lower()
    for col in ["feature", "part", "dim_no", "units"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
    return df


def check_table(raw):
    """Return a list of problems in plain words. An empty list means the CSV is OK.

    raw is the table as read from the CSV, after clean().
    Row numbers are Excel row numbers (header = row 1, first data row = row 2).
    """
    problems = []

    def excel_row(i):
        return i + 2

    missing = [col for col in REQUIRED if col not in raw.columns]
    if missing:
        return [f"Missing column(s): {', '.join(missing)}. Start from the blank template."]
    if len(raw) == 0:
        return ["The CSV has headers but no rows."]

    # number columns hold numbers, and the must-fill ones aren't blank
    for col in NUMBERS:
        text = raw[col].astype(str).str.strip()
        blank = raw[col].isna() | text.isin(["", "nan"])
        as_number = pd.to_numeric(raw[col], errors="coerce")
        for i in raw.index[~blank & as_number.isna()]:
            problems.append(f"Row {excel_row(i)}: {col} is '{raw.loc[i, col]}', it must be a number.")
        if col in MUST_FILL:
            for i in raw.index[blank]:
                problems.append(f"Row {excel_row(i)}: {col} is blank.")

    for i, r in raw.iterrows():
        where = f"Row {excel_row(i)} ({r['part']} #{r['dim_no']})"
        sign = pd.to_numeric(r["sign"], errors="coerce")
        if pd.notna(sign) and sign not in [1, -1]:
            problems.append(f"{where}: sign is {r['sign']}, it must be 1 or -1.")
        if r["ref"] not in ["yes", "no"]:
            problems.append(f"{where}: ref is '{r['ref']}', it must be yes or no.")
        if r["dist"] not in ["normal", "uniform"]:
            problems.append(f"{where}: dist is '{r['dist']}', it must be normal or uniform.")
        if r["result"] not in ["percent", "gap"]:
            problems.append(f"{where}: result is '{r['result']}', it must be percent or gap.")
        for col in ["plus_tol", "minus_tol", "new_plus_tol", "new_minus_tol"]:
            value = pd.to_numeric(r[col], errors="coerce")
            if pd.notna(value) and value < 0:
                problems.append(f"{where}: {col} is {value}. Tolerances are positive numbers.")

    # each feature: same settings on every row, lsl below usl, ref rows match the result type
    for feat in raw["feature"].unique():
        rows = raw[raw["feature"] == feat]
        for col in ["lsl", "usl", "units", "result"]:
            if rows[col].astype(str).nunique() > 1:
                problems.append(f"Feature {feat}: {col} is different between its rows "
                                f"({', '.join(rows[col].astype(str).unique())}). Use one value.")
        lsl = pd.to_numeric(rows["lsl"], errors="coerce").iloc[0]
        usl = pd.to_numeric(rows["usl"], errors="coerce").iloc[0]
        if pd.notna(lsl) and pd.notna(usl) and lsl >= usl:
            problems.append(f"Feature {feat}: lsl ({lsl}) must be smaller than usl ({usl}).")
        has_ref = (rows["ref"] == "yes").any()
        if rows["result"].iloc[0] == "percent" and not has_ref:
            problems.append(f"Feature {feat}: result is percent, but no row has ref = yes "
                            "(nothing to divide by).")
        if rows["result"].iloc[0] == "gap" and has_ref:
            problems.append(f"Feature {feat}: result is gap, but a row has ref = yes. Set it to no.")

    # the same part + dim # on several rows must carry the same numbers
    for (part, dim), rows in raw.groupby([raw["part"], raw["dim_no"].astype(str)]):
        if len(rows) > 1:
            for col in ["nominal", "plus_tol", "minus_tol"] + WHATIF:
                values = pd.to_numeric(rows[col], errors="coerce")
                if values.nunique(dropna=False) > 1:
                    row_list = ", ".join(str(excel_row(i)) for i in rows.index)
                    problems.append(f"{part} #{dim}: {col} is different on rows {row_list}. "
                                    "It's one dimension, so use one value.")
    return problems


def prepare(raw):
    """Number columns as numbers, plus each row's center, half_tol and sigma.

    Call only after check_table() returned no problems.
    """
    df = raw.copy()
    for col in NUMBERS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["sign"] = df["sign"].astype(int)
    return add_center(df)


def add_center(df):
    """Middle of each row's band, half its width, and its sigma (same formulas as the notebook)."""
    df = df.copy()
    df["center"] = ((df["nominal"] + df["plus_tol"]) + (df["nominal"] - df["minus_tol"])) / 2
    df["half_tol"] = (df["plus_tol"] + df["minus_tol"]) / 2
    df["sigma"] = np.where(df["dist"] == "uniform", df["half_tol"] / np.sqrt(3), df["half_tol"] / 3)
    return df


# ---------------------------------------------------------------- 2. the methods

def settings(data, feature):
    """lsl, usl, unit to show, decimals to round to."""
    rows = data[data["feature"] == feature]
    lsl = rows["lsl"].iloc[0]
    usl = rows["usl"].iloc[0]
    if rows["result"].iloc[0] == "percent":
        return lsl, usl, "%", 2
    return lsl, usl, rows["units"].iloc[0], 4


def worst_case(data, feature):
    rows = data[data["feature"] == feature].copy()
    rows["high"] = rows["nominal"] + rows["plus_tol"]
    rows["low"] = rows["nominal"] - rows["minus_tol"]
    rows["small"] = np.where(rows["sign"] > 0, rows["low"], rows["high"])
    rows["big"] = np.where(rows["sign"] > 0, rows["high"], rows["low"])

    stack_min = (rows["sign"] * rows["small"]).sum()
    stack_nom = (rows["sign"] * rows["nominal"]).sum()
    stack_max = (rows["sign"] * rows["big"]).sum()
    if rows["result"].iloc[0] == "gap":
        return stack_min, stack_nom, stack_max

    ref_rows = rows[rows["ref"] == "yes"]
    ref_min = (ref_rows["sign"] * ref_rows["small"]).sum()
    ref_nom = (ref_rows["sign"] * ref_rows["nominal"]).sum()
    ref_max = (ref_rows["sign"] * ref_rows["big"]).sum()
    return stack_min / ref_min * 100, stack_nom / ref_nom * 100, stack_max / ref_max * 100


def rss(data, feature):
    rows = data[data["feature"] == feature]
    stack_nom = (rows["sign"] * rows["center"]).sum()
    rss_tol = np.sqrt((rows["half_tol"] ** 2).sum())
    stack_min = stack_nom - rss_tol
    stack_max = stack_nom + rss_tol
    if rows["result"].iloc[0] == "gap":
        return stack_min, stack_nom, stack_max

    ref_rows = rows[rows["ref"] == "yes"]
    ref_height = (ref_rows["sign"] * ref_rows["center"]).sum()
    return stack_min / ref_height * 100, stack_nom / ref_height * 100, stack_max / ref_height * 100


def monte_carlo(data, feature, n=N_DRAWS, run="normal"):
    rng = np.random.default_rng(42)
    rows = data[data["feature"] == feature]
    stack = np.zeros(n)
    ref_height = np.zeros(n)

    for _, r in rows.iterrows():
        low = r["center"] - r["half_tol"]
        high = r["center"] + r["half_tol"]
        if run == "uniform" or r["dist"] == "uniform":
            draw = rng.uniform(low, high, n)
        else:
            draw = rng.normal(r["center"], r["half_tol"] / 3, n)
        stack += r["sign"] * draw
        if r["ref"] == "yes":
            ref_height += r["sign"] * draw

    if rows["result"].iloc[0] == "gap":
        return stack
    return stack / ref_height * 100


def capability(sq, lsl, usl):
    """Cp and Cpk from the Monte Carlo results.

    Cp  = does the spread fit between the limits at all (ignores where it sits)
    Cpk = does it fit where it actually sits (distance from the mean to the nearest limit)
    """
    mean = sq.mean()
    sigma = sq.std()
    cp = (usl - lsl) / (6 * sigma)
    cpl = (mean - lsl) / (3 * sigma)
    cpu = (usl - mean) / (3 * sigma)
    return mean, sigma, cp, cpl, cpu, min(cpl, cpu)


def contribution(data, feature):
    """Each dimension's share of the result's spread (its sigma² over the total), biggest first.

    Gap results: every dimension counts in full (weight 1).
    Percent results: a ref row is also part of the height we divide by, and that cancels
    some of its effect, so it counts as (1 - squeeze). At 33% squeeze its weight is 0.67.
    """
    rows = data[data["feature"] == feature]
    weight = np.ones(len(rows))
    if rows["result"].iloc[0] == "percent":
        ref_rows = rows[rows["ref"] == "yes"]
        stack_nom = (rows["sign"] * rows["center"]).sum()
        ref_height = (ref_rows["sign"] * ref_rows["center"]).sum()
        weight = np.where(rows["ref"] == "yes", 1 - stack_nom / ref_height, 1)
    var = (weight * rows["sigma"]) ** 2
    out = pd.DataFrame({"part": rows["part"], "dim_no": rows["dim_no"].astype(str),
                        "description": rows.get("description", ""),
                        "contrib_pct": (var / var.sum() * 100).round(1)})
    return out.sort_values("contrib_pct", ascending=False, kind="stable").reset_index(drop=True)


# ---------------------------------------------------------------- 3. one call for everything

def analyze(data):
    """Run every method on every feature.

    Returns one results dict per feature, with the numbers and the Monte Carlo arrays
    (the screen draws its charts from those).
    """
    results = {}
    for feat in data["feature"].unique():
        lsl, usl, unit, d = settings(data, feat)
        wc_min, wc_nom, wc_max = worst_case(data, feat)
        rss_min, rss_nom, rss_max = rss(data, feat)
        sq = monte_carlo(data, feat)
        su = monte_carlo(data, feat, run="uniform")
        mean, sigma, cp, cpl, cpu, cpk = capability(sq, lsl, usl)
        low, high = np.percentile(sq, [0.135, 99.865])
        results[feat] = {
            "feature": feat, "lsl": lsl, "usl": usl, "unit": unit, "d": d,
            "wc_min": wc_min, "wc_nom": wc_nom, "wc_max": wc_max,
            "rss_min": rss_min, "rss_nom": rss_nom, "rss_max": rss_max,
            "wc_pass": bool(wc_min >= lsl and wc_max <= usl),
            "rss_pass": bool(rss_min >= lsl and rss_max <= usl),
            "mean": mean, "sigma": sigma, "low": low, "high": high,
            "below_pct": (sq < lsl).mean() * 100, "above_pct": (sq > usl).mean() * 100,
            "uni_below_pct": (su < lsl).mean() * 100, "uni_above_pct": (su > usl).mean() * 100,
            "cp": cp, "cpl": cpl, "cpu": cpu, "cpk": cpk, "capable": bool(cpk >= CPK_TARGET),
            "sq": sq, "su": su,
            "contrib": contribution(data, feat),
            "rows": int((data["feature"] == feat).sum()),
        }
    return results


def verdict(r):
    """Plain-words lines for a feature's result card: (level, result line, fix line)."""
    out = r["below_pct"] + r["above_pct"]
    if r["capable"]:
        return "good", f"Capable: Cpk {r['cpk']:.2f} (target {CPK_TARGET})", ""
    side = "too high" if r["cpu"] < r["cpl"] else "too low"
    if r["cp"] >= CPK_TARGET:
        fix = (f"Fix: re-center. The spread already fits (Cp {r['cp']:.2f}), the middle sits {side}. "
               "Move a nominal.")
    elif r["cpk"] < 0.75 * r["cp"]:
        fix = (f"Fix: re-center AND tighten. The middle sits {side}, and even centered Cp is only "
               f"{r['cp']:.2f}. Move a nominal, then tighten the top dimension in 'What drives the spread'.")
    else:
        fix = (f"Fix: tighten tolerances. Even perfectly centered, Cp is only {r['cp']:.2f}. "
               "Start with the top dimension in 'What drives the spread'.")
    if out < 0.27:
        return "warn", f"Marginal: Cpk {r['cpk']:.2f}, below the {CPK_TARGET} target", fix
    return "bad", f"Not capable: {out:.2f}% of assemblies out of limits ({side})", fix


def summary_table(results):
    """One row per feature, rounded, for the screen and the Excel report."""
    rows = []
    for r in results.values():
        d = r["d"]
        rows.append({
            "feature": r["feature"], "unit": r["unit"], "lsl": r["lsl"], "usl": r["usl"],
            "worst case min": round(r["wc_min"], d), "worst case max": round(r["wc_max"], d),
            "worst case pass": "yes" if r["wc_pass"] else "no",
            "RSS min": round(r["rss_min"], d), "RSS nominal": round(r["rss_nom"], d),
            "RSS max": round(r["rss_max"], d), "RSS pass": "yes" if r["rss_pass"] else "no",
            "MC mean": round(r["mean"], d), "MC % below": round(r["below_pct"], 2),
            "MC % above": round(r["above_pct"], 2),
            "MC uniform % below": round(r["uni_below_pct"], 2),
            "MC uniform % above": round(r["uni_above_pct"], 2),
            "Cp": round(r["cp"], 2), "Cpk": round(r["cpk"], 2), "capable": "yes" if r["capable"] else "no",
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 4. what-if

def dimensions(data):
    """One row per unique dimension (part + dim #), for the what-if editor.

    The 'try' columns start from the CSV's new_ columns, or from today's values if blank.
    """
    dims = data.drop_duplicates(subset=["part", "dim_no"]).copy()
    out = pd.DataFrame({
        "part": dims["part"], "dim_no": dims["dim_no"].astype(str),
        "description": dims["description"] if "description" in dims else "",
        "used in": [", ".join(data.loc[(data["part"] == p) & (data["dim_no"] == n), "feature"].unique())
                    for p, n in zip(dims["part"], dims["dim_no"])],
        "nominal": dims["nominal"], "plus_tol": dims["plus_tol"], "minus_tol": dims["minus_tol"],
    })
    for col in ["nominal", "plus_tol", "minus_tol"]:
        new = dims["new_" + col]
        out["try " + col] = np.where(new.notna(), new, dims[col])
    # each "try" column next to today's value; "used in" last
    order = ["part", "dim_no", "description", "nominal", "try nominal", "plus_tol", "try plus_tol",
             "minus_tol", "try minus_tol", "used in"]
    return out[order].reset_index(drop=True)


def apply_whatif(data, dims):
    """Copy of the table with the 'try' values from the editor put in. Returns (new table, list of changes)."""
    new = data.copy()
    changes = []
    for _, d in dims.iterrows():
        match = (new["part"] == d["part"]) & (new["dim_no"].astype(str) == d["dim_no"])
        parts = []
        if d["try nominal"] != d["nominal"]:
            parts.append(f"nominal {d['nominal']:g} → {d['try nominal']:g}")
        if d["try plus_tol"] != d["plus_tol"] or d["try minus_tol"] != d["minus_tol"]:
            parts.append(f"tol +{d['plus_tol']:g}/−{d['minus_tol']:g} → "
                         f"+{d['try plus_tol']:g}/−{d['try minus_tol']:g}")
        if parts:
            new.loc[match, "nominal"] = d["try nominal"]
            new.loc[match, "plus_tol"] = d["try plus_tol"]
            new.loc[match, "minus_tol"] = d["try minus_tol"]
            changes.append(f"{d['part']} #{d['dim_no']}: " + ", ".join(parts))
    return add_center(new), changes
