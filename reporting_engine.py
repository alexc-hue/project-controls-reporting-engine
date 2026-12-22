"""
Project Controls Reporting Engine
------------------------------------
Composes the four tools in the project-controls toolkit (EVM dashboard,
schedule health, change control, risk trend) against ONE consistent
fictional programme, and produces a single integrated status report.

This adds no new analytical logic. It imports each tool's existing,
already-published metrics module unchanged (see engines/) and runs them
against one shared story, then reports what the four disciplines'
independent computations say about the same programme, side by side. The
commentary under the figures is written by hand, in data/commentary.txt.

Run:
    pip install -r requirements.txt
    python reporting_engine.py
"""

import os
import textwrap
from collections.abc import Callable

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

from engines import chart_style
from engines.change import metrics as chg_metrics
from engines.dashboard import metrics as dash_metrics
from engines.formatting import money
from engines.risk import metrics as risk_metrics
from engines.schedule import metrics as sched_metrics

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

# Edit these to match your own programme: see README ("point this at your
# own data"). They aren't read from the CSVs: BAC/PROJECT_START/STATUS_DATE
# are this fictional programme's assumptions, and swapping in your own CSVs
# without also updating these will compute a real programme against the
# wrong budget, dates, and status cutoff. The planned finish is not a
# constant: it is the baseline CPM finish from activities.csv, so the
# SPI forecast and the schedule can't disagree about it.
BAC = 2_400_000
PROJECT_START = "2026-01-05"
STATUS_DATE = "2026-08-01"


def run_dashboard_engine(planned_finish):
    """The EVM side. planned_finish is the baseline CPM finish (see main)."""
    ts = dash_metrics.load_timeseries(os.path.join(DATA_DIR, "cost_schedule_timeseries.csv"))
    milestones = dash_metrics.load_milestones(os.path.join(DATA_DIR, "milestones.csv"))
    risks = dash_metrics.load_risk_register(os.path.join(DATA_DIR, "risk_register.csv"), STATUS_DATE)
    changes = dash_metrics.load_change_register(os.path.join(DATA_DIR, "change_register.csv"))
    summary = dash_metrics.project_summary(ts, BAC)
    forecast_finish = dash_metrics.forecast_completion_date(summary["spi"], PROJECT_START, planned_finish)
    change_summary = dash_metrics.change_impact_summary(changes, BAC)
    return {
        "ts": ts, "milestones": milestones, "risks": risks, "changes": changes,
        "summary": summary, "forecast_finish": forecast_finish, "change_summary": change_summary,
    }


def run_schedule_engine():
    activities = sched_metrics.load_activities(os.path.join(DATA_DIR, "activities.csv"))
    baseline, current = sched_metrics.run_baseline_and_current(activities, PROJECT_START)
    comparison = sched_metrics.compare_schedules(activities, baseline, current)
    score = sched_metrics.schedule_health_score(comparison, baseline.project_finish, current.project_finish)
    return {"baseline": baseline, "current": current, "comparison": comparison, "score": score}


def run_change_engine():
    raw = chg_metrics.load_change_log(os.path.join(DATA_DIR, "change_log.csv"))
    changes = chg_metrics.add_cycle_and_aging(raw, STATUS_DATE)
    cum = chg_metrics.cumulative_impact(changes)
    stats = chg_metrics.summary_stats(changes)
    return {"changes": changes, "cum": cum, "stats": stats, "notes": chg_metrics.data_notes(raw, STATUS_DATE)}


def run_risk_engine():
    snapshots = risk_metrics.load_snapshots(os.path.join(DATA_DIR, "risk_snapshots.csv"))
    exposure_trend = risk_metrics.portfolio_exposure_trend(snapshots)
    latest = snapshots["snapshot_date"].max()
    trajectory = risk_metrics.per_risk_trajectory(snapshots, latest)
    effectiveness = risk_metrics.mitigation_effectiveness(snapshots)
    score = risk_metrics.risk_trajectory_score(effectiveness, snapshots)
    # Counts to print beside the exposure totals, so a rise can be read as
    # risks added or risks getting worse. risk_trajectory_score's 0-100 figure
    # isn't printed: it needs risks open in both the first and last snapshots.
    still_open = trajectory[(trajectory["last_snapshot"] == latest) & (trajectory["trend"] != "Closed/Resolved")]
    counts = {
        "open": len(still_open),
        "raised_since_first": int((still_open["first_snapshot"] > snapshots["snapshot_date"].min()).sum()),
        "closed": int((trajectory["trend"] == "Closed/Resolved").sum()),
    }
    return {"exposure_trend": exposure_trend, "trajectory": trajectory,
            "effectiveness": effectiveness, "score": score, "counts": counts}


def _run_engine(label: str, files_needed: str, fn: Callable[[], dict]) -> dict:
    """Run one engine, turning a missing/malformed data file into a clear,
    named error instead of letting a raw traceback abort the whole report
    even though the other three engines may well have already succeeded."""
    try:
        return fn()
    except FileNotFoundError as exc:
        raise SystemExit(
            f"Cannot build the integrated report: the {label} engine couldn't find "
            f"{exc.filename!r}. Needs: {files_needed} in {DATA_DIR}. See the README "
            f"for what each engine's CSV(s) require."
        ) from exc
    except KeyError as exc:
        raise SystemExit(
            f"Cannot build the integrated report: the {label} engine's data is missing "
            f"an expected column ({exc}). Needs: {files_needed} in {DATA_DIR}, with the "
            f"same columns as the standalone tool's README describes."
        ) from exc
    except ValueError as exc:
        raise SystemExit(
            f"Cannot build the integrated report: the {label} engine rejected its data: "
            f"{exc} Check {files_needed} in {DATA_DIR}."
        ) from exc


COMMENTARY_FILE = "commentary.txt"
COMMENTARY_NOTE = f"Written by hand for this programme, in data/{COMMENTARY_FILE}. Not computed."


def load_commentary() -> list[tuple[str, str]]:
    """(label, text) pairs from data/commentary.txt, or none if there is no
    such file. What the four results have in common is a judgment somebody
    makes, so it lives with the data it describes and not in the code, where
    it would be printed about any programme."""
    path = os.path.join(DATA_DIR, COMMENTARY_FILE)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = [line.strip() for line in f]
    pairs = []
    for line in lines:
        if line and not line.startswith("#"):
            label, separator, text = line.partition(": ")
            pairs.append((label, text) if separator else ("Note", line))
    return pairs


def _forecast_str(forecast_finish) -> str:
    return forecast_finish.strftime("%Y-%m-%d") if forecast_finish is not None else "not yet forecastable"


def print_report(dash: dict, sched: dict, chg: dict, rsk: dict, commentary: list[tuple[str, str]]) -> None:
    dash_summary, sched_score, chg_stats, risk_score = dash["summary"], sched["score"], chg["stats"], rsk["score"]
    counts = rsk["counts"]

    print("=" * 68)
    print("INTEGRATED PROGRAMME STATUS REPORT")
    print("Thornmere LNG Compressor Station Retrofit, as of", STATUS_DATE)
    print("=" * 68)
    print()
    forecast_finish, change_summary = dash["forecast_finish"], dash["change_summary"]
    forecast_str = _forecast_str(forecast_finish)

    print("COST / EVM (dashboard engine)")
    print(f"  SPI {dash_summary['spi']:.2f}  CPI {dash_summary['cpi']:.2f}  EAC (original scope) {money(dash_summary['eac'])}  "
          f"VAC {money(dash_summary['vac'])}")
    print(f"  SPI-based finish, a cross-check: {forecast_str}   "
          f"Revised budget (BAC + approved changes): {money(change_summary['revised_budget'])}")
    print()
    print("SCHEDULE (schedule health engine)")
    print(f"  Forecast finish: {_forecast_str(sched['current'].project_finish)} ({sched_score['slip_days']:+d}d)  "
          f"Schedule Health Score: {sched_score['total_score']}/100  "
          f"Critical/near-critical: {sched_score['pct_activities_critical_or_near']}%")
    print()
    print("CHANGE CONTROL (change engine)")
    print(f"  Approved: {money(chg_stats['approved_cost_impact'])}  "
          f"({chg_stats['approved_schedule_days']:+d}d, sum of individual estimates)   "
          f"Pending: {money(chg_stats['pending_cost_exposure'])}   "
          f"Stale pending: {chg_stats['stale_pending_count']}")
    for note in chg["notes"]:
        print(f"  Data quality: {note}")
    print()
    print("RISK (risk trend engine)")
    print(f"  Open exposure: {risk_score['first_total_exposure']} -> {risk_score['last_total_exposure']} "
          f"({risk_score['exposure_pct_change']:+.1f}%), first to latest snapshot")
    print(f"  Open risks: {counts['open']}, of which raised since the first snapshot: {counts['raised_since_first']}   "
          f"Closed: {counts['closed']}")
    print(f"  Mitigations judged effective: {risk_score['effective_mitigations']} of "
          f"{risk_score['assessable_mitigations']} old enough to judge")
    print()

    if commentary:
        print("-" * 68)
        print("COMMENTARY")
        print(COMMENTARY_NOTE)
        print("-" * 68)
        print()
        for label, text in commentary:
            print(textwrap.fill(f"{label}: {text}", width=76))
            print()


# Past this many activities the names on the schedule panel would overlap.
MAX_NAMED_ACTIVITIES = 30


def chart_integrated_summary(dash: dict, sched: dict, chg: dict, rsk: dict) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))

    ax = axes[0, 0]
    ts = dash["ts"]
    actuals = dash_metrics.actuals_only(ts)
    # Figures are cumulative to the end of each month; the loader parses
    # "2026-07" as the 1st.
    month_end = pd.offsets.MonthEnd(0)
    ax.plot((ts["period_label"] + month_end).to_numpy(), ts["planned_value_cum"].to_numpy(),
            label="Planned (PV)", color=chart_style.SERIES_1, linewidth=2)
    ax.plot((actuals["period_label"] + month_end).to_numpy(), actuals["earned_value_cum"].to_numpy(),
            label="Earned (EV)", color=chart_style.SERIES_2, linewidth=2, marker="o", markersize=4)
    ax.plot((actuals["period_label"] + month_end).to_numpy(), actuals["actual_cost_cum"].to_numpy(),
            label="Actual (AC)", color=chart_style.SERIES_3, linewidth=2, marker="o", markersize=4)
    ax.set_title("Cost / EVM (cumulative, at month end)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x / 1e6:.1f}M"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=-1, interval=max(1, len(ts) // 10)))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.legend(fontsize=8)
    ax.grid(color=chart_style.GRID, linewidth=0.6)
    ax.tick_params(axis="x", rotation=30)

    ax = axes[0, 1]
    comparison = sched["comparison"]
    colors = {"CRITICAL": chart_style.STATUS_CRITICAL, "near-critical": chart_style.STATUS_WARNING,
              "ok": chart_style.STATUS_GOOD}
    ordered = comparison.sort_values("current_start")
    tags = ["CRITICAL" if crit else ("near-critical" if near else "ok")
            for crit, near in zip(ordered["is_critical"], ordered["is_near_critical"])]
    start_num = mdates.date2num(ordered["current_start"])
    ax.barh(range(len(ordered)), mdates.date2num(ordered["current_finish"]) - start_num, left=start_num,
            color=[colors[t] for t in tags], height=0.6)
    if len(ordered) <= MAX_NAMED_ACTIVITIES:
        ax.set_yticks(range(len(ordered)))
        ax.set_yticklabels(ordered["activity_name"], fontsize=7)
    else:
        ax.set_yticks([])
    ax.invert_yaxis()  # first activity at the top, as on a bar chart from P6
    ax.set_title("Schedule (current, colored by criticality)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c, label=k) for k, c in colors.items()]
    ax.legend(handles=handles, loc="lower left", fontsize=7)
    ax.xaxis_date()
    ax.tick_params(axis="x", rotation=30)

    ax = axes[1, 0]
    cum = chg["cum"]
    ax.step(cum["date_decided"].to_numpy(), cum["cum_cost"].to_numpy(), where="post",
            color=chart_style.SERIES_1, linewidth=2)
    ax.scatter(cum["date_decided"].to_numpy(), cum["cum_cost"].to_numpy(), color=chart_style.SERIES_1, s=20)
    ax.axhline(0, color=chart_style.INK, linewidth=0.8, alpha=0.6)
    ax.set_title("Cumulative Approved Change Cost")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: money(x)))
    ax.grid(color=chart_style.GRID, linewidth=0.6)
    ax.tick_params(axis="x", rotation=30)

    ax = axes[1, 1]
    trend = rsk["exposure_trend"]
    ax.plot(trend["snapshot_date"].to_numpy(), trend["total_exposure"].to_numpy(),
            color=chart_style.SERIES_1, linewidth=2, marker="o")
    ax.set_title("Open Risk Exposure (sum of probability x impact)")
    ax.grid(color=chart_style.GRID, linewidth=0.6)
    ax.tick_params(axis="x", rotation=30)

    chart_style.apply_chrome(fig, axes)
    fig.suptitle("Thornmere LNG Compressor Station Retrofit: Four Disciplines, One Programme",
                 fontsize=13, color=chart_style.INK)
    fig.tight_layout()
    fig.savefig(os.path.join(ASSETS_DIR, "integrated_summary.png"), dpi=140, facecolor=chart_style.CHART_BG)
    plt.close(fig)


def write_report_markdown(dash: dict, sched: dict, chg: dict, rsk: dict, commentary: list[tuple[str, str]]) -> None:
    dash_summary, sched_score, chg_stats, risk_score = dash["summary"], sched["score"], chg["stats"], rsk["score"]
    counts = rsk["counts"]
    forecast_finish, change_summary = dash["forecast_finish"], dash["change_summary"]
    forecast_str = _forecast_str(forecast_finish)
    lines = [
        "# Integrated Programme Status Report",
        "",
        f"**Thornmere LNG Compressor Station Retrofit**, as of {STATUS_DATE}",
        "",
        "| Discipline | Headline |",
        "|---|---|",
        f"| Cost / EVM | SPI {dash_summary['spi']:.2f}, CPI {dash_summary['cpi']:.2f}, EAC (original scope) {money(dash_summary['eac'])} |",
        f"| Cost cross-checks | SPI-based finish {forecast_str}, revised budget (BAC + approved changes) "
        f"{money(change_summary['revised_budget'])} |",
        f"| Schedule | Forecast finish {_forecast_str(sched['current'].project_finish)} "
        f"({sched_score['slip_days']:+d}d), Health Score {sched_score['total_score']}/100 |",
        f"| Change Control | Approved {money(chg_stats['approved_cost_impact'])} "
        f"({chg_stats['approved_schedule_days']:+d}d, sum of individual estimates), "
        f"pending {money(chg_stats['pending_cost_exposure'])} |",
        f"| Risk | Open exposure {risk_score['first_total_exposure']} -> {risk_score['last_total_exposure']} "
        f"({risk_score['exposure_pct_change']:+.1f}%), {counts['open']} open "
        f"({counts['raised_since_first']} raised since the first snapshot), {counts['closed']} closed, "
        f"{risk_score['effective_mitigations']} of {risk_score['assessable_mitigations']} mitigations judged "
        f"effective |",
        "",
    ]
    for note in chg["notes"]:
        lines += [f"**Change log, data quality:** {note}", ""]
    if commentary:
        lines += ["## Commentary", "", f"*{COMMENTARY_NOTE}*", ""]
        lines += [f"- **{label}:** {text}" for label, text in commentary]
        lines.append("")
    with open(os.path.join(ASSETS_DIR, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main() -> None:
    os.makedirs(ASSETS_DIR, exist_ok=True)

    # Schedule first: its baseline finish is the dashboard's planned finish.
    sched_result = _run_engine("schedule", "activities.csv", run_schedule_engine)
    planned_finish = sched_result["baseline"].project_finish
    dash_result = _run_engine(
        "dashboard", "cost_schedule_timeseries.csv, milestones.csv, risk_register.csv, change_register.csv",
        lambda: run_dashboard_engine(planned_finish),
    )
    chg_result = _run_engine("change", "change_log.csv", run_change_engine)
    rsk_result = _run_engine("risk", "risk_snapshots.csv", run_risk_engine)
    commentary = load_commentary()

    print_report(dash_result, sched_result, chg_result, rsk_result, commentary)
    chart_integrated_summary(dash_result, sched_result, chg_result, rsk_result)
    write_report_markdown(dash_result, sched_result, chg_result, rsk_result, commentary)

    print("-" * 68)
    print(f"Integrated chart and report.md saved to {ASSETS_DIR}")


if __name__ == "__main__":
    main()
