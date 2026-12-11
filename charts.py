"""The pictures. Each function takes results from stackup.py and returns a matplotlib figure."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BLUE = "#257de0"
ORANGE = "#f47230"
GREEN = "#2e9e4f"
GREY = "#666666"


def _axis_label(unit):
    return "Squeeze (%)" if unit == "%" else f"Gap ({unit})"


def _spec_band(ax, lsl, usl):
    ax.axvspan(lsl, usl, color=GREEN, alpha=0.08, zorder=0)
    ax.axvline(lsl, color=GREY, linestyle="--", linewidth=1)
    ax.axvline(usl, color=GREY, linestyle="--", linewidth=1)


def _tidy(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", linewidth=0.8)
    ax.set_axisbelow(True)


def histogram(r):
    """Monte Carlo hill for one feature, with the spec band, worst case and RSS lines."""
    lsl, usl, unit = r["lsl"], r["usl"], r["unit"]
    pad = (usl - lsl) * 0.25
    x_min = min(r["su"].min(), r["wc_min"], lsl - pad)
    x_max = max(r["su"].max(), r["wc_max"], usl + pad)
    bins = np.linspace(x_min, x_max, 120)

    fig, ax = plt.subplots(figsize=(10, 4.2))
    _spec_band(ax, lsl, usl)
    ax.hist(r["su"], bins=bins, color=ORANGE, alpha=0.35, label="Monte Carlo, every dim uniform (pessimistic)")
    ax.hist(r["sq"], bins=bins, color=BLUE, alpha=0.65, label="Monte Carlo, normal (main result)")
    ax.axvline(r["wc_min"], color="#d62728", linestyle="--", linewidth=1.5, label="Worst case")
    ax.axvline(r["wc_max"], color="#d62728", linestyle="--", linewidth=1.5)
    ax.axvline(r["rss_min"], color="black", linestyle=":", linewidth=1.5, label="RSS")
    ax.axvline(r["rss_max"], color="black", linestyle=":", linewidth=1.5)

    top = ax.get_ylim()[1] * 1.25
    ax.set_ylim(0, top)
    ax.text(lsl, top * 0.97, f" LSL {lsl:g}", va="top", fontsize=9)
    ax.text(usl, top * 0.97, f" USL {usl:g}", va="top", fontsize=9)
    ax.set_xlim(x_min, x_max)
    ax.set_xlabel(_axis_label(unit))
    ax.set_ylabel("Assemblies (of 100,000)")
    _tidy(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False, fontsize=9)
    fig.tight_layout()
    return fig


def contribution(r):
    """Horizontal bars: each dimension's share of the spread, biggest on top."""
    t = r["contrib"].sort_values("contrib_pct")
    labels = [f"{p} (new)" if d == "new" else f"{p} #{d}" for p, d in zip(t["part"], t["dim_no"])]
    fig, ax = plt.subplots(figsize=(6.5, 1.0 + 0.45 * len(t)))
    colors = [BLUE if i == len(t) - 1 else "#9cc3ef" for i in range(len(t))]
    bars = ax.barh(range(len(t)), t["contrib_pct"], color=colors)
    ax.set_yticks(range(len(t)), labels)
    ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=9)
    ax.set_xlim(0, t["contrib_pct"].max() * 1.18)
    ax.set_xlabel("Share of spread (%)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def before_after(before, after, title):
    """Two Monte Carlo hills for one feature: today (orange) vs the what-if (blue)."""
    lsl, usl, unit, d = before["lsl"], before["usl"], before["unit"], before["d"]
    pad = (usl - lsl) * 0.25
    x_min = min(before["sq"].min(), after["sq"].min(), lsl - pad)
    x_max = max(before["sq"].max(), after["sq"].max(), usl + pad)
    bins = np.linspace(x_min, x_max, 120)

    fig, ax = plt.subplots(figsize=(10, 4.6))
    _spec_band(ax, lsl, usl)
    for name, r, color in [("Before", before, ORANGE), ("After", after, BLUE)]:
        ax.hist(r["sq"], bins=bins, color=color, alpha=0.6, edgecolor="white", linewidth=0.5,
                label=f"{name}   mean {r['mean']:.{d}f} {unit}   Cpk {r['cpk']:.2f}")

    top = ax.get_ylim()[1] * 1.35
    ax.set_ylim(0, top)
    ax.text(lsl, top * 0.97, f" LSL {lsl:g}", va="top", fontsize=9)
    ax.text(usl, top * 0.97, f" USL {usl:g}", va="top", fontsize=9)
    for name, r, color, height in [("Before", before, ORANGE, 0.86), ("After", after, BLUE, 0.72)]:
        ax.text(r["mean"], top * height, f"{name}: {r['below_pct']:.2f}% below, {r['above_pct']:.2f}% above",
                ha="center", color=color, fontsize=9, fontweight="bold")
    ax.set_title(title, loc="left", fontsize=11)
    ax.set_xlim(x_min, x_max)
    ax.set_xlabel(_axis_label(unit))
    ax.set_ylabel("Assemblies (of 100,000)")
    _tidy(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, frameon=False, fontsize=9)
    fig.tight_layout()
    return fig
