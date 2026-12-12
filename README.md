# Tolerance stack-up analyzer

[![Open the web app](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://tolerance-stackup-analyzer.streamlit.app) [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/farazghazali-droid/tolerance-stackup-analyzer/blob/main/tolerance_stackup_analyzer.ipynb)

A Python tool (a web app and a notebook) that takes any linear tolerance stack from one CSV file and answers the questions a design engineer asks:

- **Worst case**: what happens if every part sits at its limit at once?
- **RSS**: how wide is the realistic spread?
- **Monte Carlo** (100,000 simulated assemblies): what share of assemblies falls outside the limits?
- **Cp and Cpk**: is the design capable (Cpk ≥ 1.33)? And if not, is it a centering problem (Cp high) or a spread problem (Cp low)?
- **Contribution**: which dimension drives the spread, and is worth tightening first?
- **What-if**: try a new nominal or a tighter tolerance from the CSV and see before vs after, with no code to edit.

It handles two kinds of results: **% squeeze** of a soft part (seal bead, gasket, foam pad) and a **plain gap** in inches or mm (pin in hole, end play). Each feature carries its own limits and units.

I'm a mechanical / product engineer (GD&T, DFM for injection molding). I built this from a real valve-seal squeeze analysis at work. This public version runs on made-up examples only.

![Before vs after: a 0.008 in change to one body dimension moves the shoulder squeeze back inside 15–35%](docs/images/whatif_valve_shoulder.png)

## Web app (no code)

**[Open the app](https://tolerance-stackup-analyzer.streamlit.app)**: pick an example or drop in your CSV. You get a pass/fail card per feature, the charts, a what-if table you edit right on the page, and an Excel report to download.

![The web app: one card per feature with Cpk and % out of limits](docs/images/app_results.png)

**For company or confidential data, run the app on your own computer** so the CSV never leaves it:

1. Install Python from python.org (tick **Add Python to PATH**).
2. On this page: **Code → Download ZIP**, and unzip it.
3. Windows: double-click **`run_app.bat`**. Mac/Linux: `pip install -r requirements.txt` then `streamlit run app.py`.

The app opens in your browser at `localhost:8501`. It only runs on your machine.

![What-if: change a value in the blue columns and see before vs after](docs/images/app_whatif.png)

## What's in the repo

| file | what it is |
|---|---|
| `app.py` | the web app screen (Streamlit) |
| `stackup.py` | the math: input check, worst case, RSS, Monte Carlo, Cp and Cpk, contribution, what-if |
| `charts.py` | the app's charts |
| `run_app.bat`, `requirements.txt` | start the app on Windows; the Python packages it needs |
| `tolerance_stackup_analyzer.ipynb` | the notebook, saved with its results for the valve example |
| `examples/valve_example.csv` | made-up valve: diaphragm bead and shoulder squeeze (%), stem-in-bore clearance (in) |
| `examples/battery_example.csv` | made-up battery module: foam pad squeeze between 4 cells (%), busbar hole on a terminal stud (mm) |
| `stack_table_template.csv` | blank template with every column, to start your own stack |
| `docs/HOW_IT_WORKS.html` | the code, cell by cell in run order, with the value Python holds after each step (download and open in a browser) |
| `docs/example_assemblies.html` | drawings of the two example assemblies with every dimension number |

## How to run the notebook

**On your computer:** `pip install pandas numpy matplotlib jupyter`, then open the notebook and **Run all**.

**In Google Colab:** click the **Open in Colab** button at the top of this page, then **Runtime → Run all**. It runs the valve example straight away. To run your own CSV there, upload it with the Files panel (folder icon on the left) and put its name in `FILE`.

**To analyze your own stack:** fill a copy of `stack_table_template.csv`, set `FILE` in the first code cell to its path, and Run all. An input check runs first. If the CSV has typing mistakes, it lists each one with its row number and stops before any math.

## The CSV: one row per dimension

The rule for every stack: **result = Σ (sign × dimension)**. For a **percent** result, that sum is divided by the **ref height** (the same sum over the rows marked `ref = yes`) × 100. For a **gap** result, the sum is the answer.

| column | meaning | how to fill it |
|---|---|---|
| `feature` | which result the row belongs to | same name on every row of one feature |
| `part`, `drawing`, `dim_no`, `description` | where the dimension comes from | `dim_no` can be `new` if it isn't on a drawing yet |
| `nominal`, `plus_tol`, `minus_tol` | the dimension | tolerances as positive numbers |
| `sign` | +1 adds to the result, −1 subtracts | ask: *"if this dimension gets bigger, does my answer get bigger?"* yes → 1, no → −1 |
| `ref` | part of the height a % is divided by? | ask: *"is it part of the soft part's own height?"* yes / no (gap features: always no) |
| `dist` | how it varies in Monte Carlo | `normal`, or `uniform` for one-sided callouts such as flatness |
| `lsl`, `usl` | the feature's limits | same on every row of the feature |
| `units`, `result` | `in` / `mm`; `percent` or `gap` | same on every row of the feature |
| `tol_source` | where the tolerance came from | free text |
| `new_nominal`, `new_plus_tol`, `new_minus_tol` | the what-if | a value to try; blank = no change |

## Example results (valve)

| feature | limits | worst case | RSS | Monte Carlo: % outside | Cp | Cpk |
|---|---|---|---|---|---|---|
| valve_bead | 15–35 % | 17.70 – 31.22 % | 20.65 – 28.65 % | 0.00 % | 2.64 | **2.55** |
| valve_shoulder | 15–35 % | 5.94 – 54.26 % | 22.75 – 43.33 % | 25.86 % above | 1.10 | **0.22** |
| valve_stem_fit | 0.002–0.010 in | 0.0040 – 0.0080 in | 0.0046 – 0.0074 in | 0.00 % | 2.82 | **2.82** |

The shoulder is over-squeezed: its middle sits too high **and** its spread is wide. The what-if in the CSV (body dimension #20 from 0.200 to 0.208 in) brings it to **Cpk 0.95**. Adding ±0.003 tolerances on its five main dimensions reaches **1.30**. Its Cp is only 1.10: even perfectly centered it can't reach 1.33, so tightening is the real fix.

![Monte Carlo histograms for each valve feature, with worst-case and RSS limits](docs/images/histograms_valve.png)

![Share of spread by dimension](docs/images/contribution_valve.png)

## Assumptions

- Dimensions vary **independently** of each other.
- Normal rows: ±tolerance = ±3σ (a centered, stable process). Uniform rows: any value in the band is equally likely.
- Monte Carlo uses a fixed seed (42), so results repeat exactly; 100,000 assemblies changes the % outside by about 0.1 or less compared with 1,000,000.
- These are models. Only measurements from real parts (a capability study) confirm the spread and centering.

## Built with

Python, pandas, NumPy, Matplotlib, Jupyter / Google Colab.
