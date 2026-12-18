"""Tolerance stack-up analyzer: the screen.

Run it with:   streamlit run app.py
The math is in stackup.py, the pictures in charts.py. This file only lays out the page.
"""
import io
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

import charts
import stackup

HERE = Path(__file__).parent
EXAMPLES = {
    "Valve: diaphragm seal squeeze + stem fit": HERE / "examples" / "valve_example.csv",
    "Battery module: foam pad squeeze + busbar fit": HERE / "examples" / "battery_example.csv",
}
APPS = HERE / "examples" / "applications"
EXAMPLES.update({
    "Application: clearance fit (shaft in bushing)": APPS / "clearance_fit.csv",
    "Application: interference fit (barb in tubing)": APPS / "interference_fit.csv",
    "Application: end play (riser stem and seat)": APPS / "end_play.csv",
    "Application: flush / step (cap on body)": APPS / "flush_step.csv",
    "Application: thread engagement": APPS / "engagement_length.csv",
    "Application: overall length (stack height)": APPS / "overall_length.csv",
    "Application: minimum wall (hole near an edge)": APPS / "minimum_wall.csv",
    "Application: spring installed length + compression": APPS / "spring.csv",
    "Application: O-ring squeeze (piston seal)": APPS / "oring_squeeze.csv",
})
TEMPLATE = HERE / "stack_table_template.csv"
MATH_FILE = (HERE / "stackup.py").read_bytes()

st.set_page_config(page_title="Tolerance Stack-up Analyzer", page_icon="📐", layout="wide")


# ---------------------------------------------------------------- helpers

@st.cache_data(show_spinner="Simulating 100,000 assemblies per feature…")
def run_analysis(df, math_file):
    # math_file is only here so saved answers are thrown away when stackup.py changes
    return stackup.analyze(df)


def show(fig):
    st.pyplot(fig, width="stretch")
    plt.close(fig)


def fmt(value, d):
    return f"{value:.{d}f}"


def excel_report(name, raw, summary, results, whatif_rows):
    """Every table in one Excel file, one sheet each."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as xl:
        summary.to_excel(xl, sheet_name="Summary", index=False)
        contrib = pd.concat([r["contrib"].assign(feature=f) for f, r in results.items()])
        contrib[["feature", "part", "dim_no", "description", "contrib_pct"]].to_excel(
            xl, sheet_name="Contribution", index=False)
        if whatif_rows is not None and len(whatif_rows):
            whatif_rows.to_excel(xl, sheet_name="What-if", index=False)
        raw.to_excel(xl, sheet_name="Input CSV", index=False)
        for sheet in xl.sheets.values():
            for column in sheet.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in column)
                sheet.column_dimensions[column[0].column_letter].width = min(max(10, width + 2), 45)
    return buffer.getvalue()


# ---------------------------------------------------------------- sidebar: step 1, get the data

with st.sidebar:
    st.header("1 · Your stack")
    source = st.radio("Data", ["Try an example", "Upload my CSV"], label_visibility="collapsed")
    if source == "Try an example":
        choice = st.selectbox("Example", list(EXAMPLES))
        file_name = EXAMPLES[choice].name
        raw_csv = EXAMPLES[choice].read_bytes()
    else:
        upload = st.file_uploader("Drop your CSV here", type="csv")
        file_name = upload.name if upload else None
        raw_csv = upload.getvalue() if upload else None

    st.divider()
    st.subheader("New stack?")
    st.download_button("⬇ Blank template (CSV)", TEMPLATE.read_bytes(), "stack_table_template.csv",
                       "text/csv", width="stretch")
    st.download_button("⬇ Filled example (CSV)", EXAMPLES[list(EXAMPLES)[0]].read_bytes(),
                       "valve_example.csv", "text/csv", width="stretch")
    with st.expander("How to fill the CSV"):
        st.markdown("""
One row per dimension. Open the template in Excel, fill it, **Save As → CSV**.

| column | fill with |
|---|---|
| `feature` | name of the result, same on all its rows |
| `part`, `dim_no` | where the dimension is on the drawing (`new` if not yet) |
| `nominal`, `plus_tol`, `minus_tol` | tolerances as positive numbers |
| `sign` | **1** if this dim getting bigger makes the result bigger, else **-1** |
| `ref` | **yes** if it's part of the soft part's own height (for a %), else **no** |
| `dist` | `normal`, or `uniform` for one-sided callouts (flatness) |
| `lsl`, `usl` | the feature's limits |
| `units` | `in` or `mm` |
| `result` | `percent` (squeeze) or `gap` |
| `new_…` | optional what-if values, blank = no change |
""")
    st.caption("Uploaded files stay in this session only. For company data, run the app on your "
               "own computer (see the README).")


# ---------------------------------------------------------------- main page

st.title("📐 Tolerance Stack-up Analyzer")
st.write("Worst case, RSS, Monte Carlo (100,000 assemblies), Cp and Cpk, what drives the spread, "
         "and what-if, from one CSV.")

if raw_csv is None:
    st.info("**Start here:** pick **Try an example** in the left panel, or upload your own CSV. "
            "No CSV yet? Download the blank template on the left.")
    c1, c2, c3 = st.columns(3)
    c1.markdown("**1. Fill**  \nOne row per dimension in the template (Excel → Save As CSV).")
    c2.markdown("**2. Upload**  \nThe app checks the CSV first and tells you any row to fix.")
    c3.markdown("**3. Read**  \nPass / fail per feature, charts, what-if, and an Excel report.")
    st.stop()

# step 2: read and check
try:
    raw = stackup.clean(pd.read_csv(io.BytesIO(raw_csv)))
except Exception as e:
    st.error(f"Couldn't read **{file_name}** as a CSV ({e}). In Excel use **Save As → CSV (comma delimited)**.")
    st.stop()

problems = stackup.check_table(raw)
if problems:
    st.error(f"**{file_name}** has {len(problems)} thing(s) to fix before any math runs:")
    st.markdown("\n".join(f"- {p}" for p in problems))
    st.caption("Row numbers are Excel rows (the header is row 1). Fix them in Excel, save, and upload again.")
    with st.expander("Your table, as uploaded"):
        st.dataframe(raw, width="stretch")
    st.stop()

df = stackup.prepare(raw)
results = run_analysis(df, MATH_FILE)
summary = stackup.summary_table(results)
features = list(results)

st.success(f"**{file_name}** · check passed · {len(df)} rows · {len(features)} feature(s)")

# step 3: one card per feature
st.subheader("Results")
cards = st.columns(min(len(features), 3))
for i, feat in enumerate(features):
    r = results[feat]
    level, line, fix = stackup.verdict(r)
    icon = {"good": "✅", "warn": "⚠️", "bad": "❌"}[level]
    with cards[i % len(cards)].container(border=True):
        st.markdown(f"#### {icon} {feat}")
        st.caption(f"Limits {r['lsl']:g} – {r['usl']:g} {r['unit']} · {r['rows']} dimensions")
        m1, m2 = st.columns(2)
        m1.metric("Cpk", f"{r['cpk']:.2f}", help="Fits where it sits? Distance from the mean to the "
                  "nearest limit ÷ 3σ. 1.33 or more = capable")
        m2.metric("Cp", f"{r['cp']:.2f}", help="Fits at all? (USL − LSL) ÷ 6σ, ignores where the middle "
                  "sits. Cp much bigger than Cpk = a centering problem")
        m1.metric("Out of limits", f"{r['below_pct'] + r['above_pct']:.2f}%",
                  help="Share of 100,000 simulated assemblies outside the limits")
        {"good": st.success, "warn": st.warning, "bad": st.error}[level](line)
        if fix:
            st.caption(fix)

with st.expander("📋 Your table (the CSV rows)"):
    st.dataframe(raw, width="stretch", hide_index=True)

tab_table, tab_mc, tab_contrib, tab_whatif, tab_help = st.tabs(
    ["📊 All numbers", "🎲 Monte Carlo", "🧩 What drives the spread", "🔧 What-if", "❓ How to read this"])

# ---- all numbers
with tab_table:
    st.markdown("**Worst case** = every part at its limit at once. **RSS** = the realistic spread "
                "(±3σ). **Monte Carlo** = share of 100,000 simulated assemblies outside the limits.")
    st.dataframe(summary, width="stretch", hide_index=True)

# ---- Monte Carlo
with tab_mc:
    feat = st.selectbox("Feature", features, key="mc_feature")
    r = results[feat]
    d = r["d"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Mean", f"{fmt(r['mean'], d)} {r['unit']}")
    c2.metric("99.73% of assemblies between", f"{fmt(r['low'], d)} – {fmt(r['high'], d)}")
    c3.metric(f"Below {r['lsl']:g}", f"{r['below_pct']:.2f}%")
    c4.metric(f"Above {r['usl']:g}", f"{r['above_pct']:.2f}%")
    show(charts.histogram(r))
    st.caption(f"Pessimistic check (every dimension uniform): {r['uni_below_pct']:.2f}% below, "
               f"{r['uni_above_pct']:.2f}% above.")

# ---- contribution
with tab_contrib:
    feat = st.selectbox("Feature", features, key="contrib_feature")
    r = results[feat]
    top = r["contrib"].iloc[0]
    st.info(f"**Tighten {top['part']} #{top['dim_no']} first** ({top['description']}): "
            f"it causes **{top['contrib_pct']:.1f}%** of the spread in {feat}.")
    left, right = st.columns([3, 2])
    with left:
        show(charts.contribution(r))
    with right:
        st.dataframe(r["contrib"][["part", "dim_no", "contrib_pct"]].rename(columns={"contrib_pct": "% of spread"}),
                     width="stretch", hide_index=True)

# ---- what-if
whatif_rows = None
with tab_whatif:
    st.markdown("Change any **try** cell (blue columns) and press Enter. "
                "Before vs after updates right away. A dimension used by two features changes in both.")
    if "editor_round" not in st.session_state:
        st.session_state.editor_round = 0
    dims = stackup.dimensions(df)
    edited = st.data_editor(
        dims, hide_index=True, width="stretch",
        key=f"whatif_{file_name}_{st.session_state.editor_round}",
        disabled=["part", "dim_no", "description", "used in", "nominal", "plus_tol", "minus_tol"],
        column_config={
            "try nominal": st.column_config.NumberColumn("🔵 try nominal", step=0.0001, format="%.4f"),
            "try plus_tol": st.column_config.NumberColumn("🔵 try +tol", min_value=0.0, step=0.0001, format="%.4f"),
            "try minus_tol": st.column_config.NumberColumn("🔵 try −tol", min_value=0.0, step=0.0001, format="%.4f"),
        })
    if st.button("↺ Reset to the CSV values"):
        st.session_state.editor_round += 1
        st.rerun()

    edited = edited.fillna({c: dims[c] for c in ["try nominal", "try plus_tol", "try minus_tol"]})
    df_new, changes = stackup.apply_whatif(df, edited)
    if not changes:
        st.info("No changes yet. Type a new value in a **try** column to see before vs after.")
    else:
        st.markdown("**Changes:**  \n" + "  \n".join(f"• {c}" for c in changes))
        results_new = run_analysis(df_new, MATH_FILE)
        rows = []
        for feat in features:
            b, a = results[feat], results_new[feat]
            rows.append({"feature": feat, "unit": b["unit"],
                         "Cpk before": round(b["cpk"], 2), "Cpk after": round(a["cpk"], 2),
                         "Cp before": round(b["cp"], 2), "Cp after": round(a["cp"], 2),
                         "% out before": round(b["below_pct"] + b["above_pct"], 2),
                         "% out after": round(a["below_pct"] + a["above_pct"], 2),
                         "mean before": round(b["mean"], b["d"]), "mean after": round(a["mean"], a["d"])})
        whatif_rows = pd.DataFrame(rows)
        st.dataframe(whatif_rows, width="stretch", hide_index=True)

        touched = df_new.loc[(df_new[["nominal", "plus_tol", "minus_tol"]] !=
                              df[["nominal", "plus_tol", "minus_tol"]]).any(axis=1), "feature"].unique()
        title = changes[0] if len(changes) == 1 else f"{len(changes)} dimensions changed"
        for feat in touched:
            show(charts.before_after(results[feat], results_new[feat], f"{feat}: {title}"))

        # save the try values back into the CSV's new_ columns
        out = raw.copy()
        for _, d in edited.iterrows():
            match = (out["part"] == d["part"]) & (out["dim_no"].astype(str) == d["dim_no"])
            for col in ["nominal", "plus_tol", "minus_tol"]:
                changed = d["try " + col] != d[col]
                out.loc[match, "new_" + col] = d["try " + col] if changed else None
        st.download_button("⬇ CSV with these what-if values", out.to_csv(index=False).encode(),
                           file_name.replace(".csv", "_whatif.csv"), "text/csv")

# ---- help
with tab_help:
    st.markdown(f"""
**The cards** · ✅ Cpk ≥ {stackup.CPK_TARGET} (capable) · ⚠️ few or no assemblies out, but Cpk under target ·
❌ assemblies out of limits.

**Worst case** puts every dimension at the end of its tolerance that pushes the result the same way.
It almost never happens in production, so failing worst case alone isn't a reason to change a design.

**RSS** adds the tolerances as √(sum of squares): the realistic ±3σ band when dimensions vary independently.

**Monte Carlo** builds 100,000 virtual assemblies with random dimensions inside their tolerances
(±tol = ±3σ, normal; `uniform` rows equally likely anywhere in the band) and counts how many land outside the limits.

**Cpk** = distance from the mean to the nearest limit ÷ 3σ. Under 1 means out-of-limit parts are expected.

**Cp** = (USL − LSL) ÷ 6σ: would the spread fit if it were perfectly centered? Read the two together:
Cp high but Cpk low → only the centering is off, move a nominal. Cp low too → the spread is too wide, tighten tolerances.

**What drives the spread** = each dimension's σ² as a share of the total. Tighten the top one first.
For percent results, the soft part's own dimensions count for less: they also change the height we divide by.

**Percent results** (squeeze) are divided by the soft part's own height, the rows with `ref = yes`.
**Gap results** are the plain sum, in the feature's units.

Assumptions: dimensions vary independently; processes are centered (±tol = ±3σ); linear 1-D stack.
""")

# ---------------------------------------------------------------- report
st.divider()
st.download_button("⬇ Download the full report (Excel)",
                   excel_report(file_name, raw, summary, results, whatif_rows),
                   file_name.replace(".csv", "_report.xlsx"),
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                   type="primary")
