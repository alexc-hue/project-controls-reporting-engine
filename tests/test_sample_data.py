"""The sample programme has to agree with itself.

The four engines read separate files about one programme, and the commentary
quotes figures from all of them. Up to 1.2.6 they disagreed: the register had
R01 closed while the snapshots never closed it, two freight risks stayed open
after the freight had arrived, and the commentary put $57,000 of approved
changes down to the rotor delay when $35,000 of it was.
"""

from __future__ import annotations

import os

import pandas as pd
import pytest

import reporting_engine as engine


def _read(name, **kwargs):
    return pd.read_csv(os.path.join(engine.DATA_DIR, name), **kwargs)


@pytest.fixture(scope="module")
def results():
    sched = engine.run_schedule_engine()
    dash = engine.run_dashboard_engine(sched["baseline"].project_finish)
    return {"sched": sched, "dash": dash, "chg": engine.run_change_engine(), "rsk": engine.run_risk_engine()}


@pytest.fixture(scope="module")
def commentary():
    return dict(engine.load_commentary())


# --- one file against another -----------------------------------------------

def test_risk_register_matches_the_last_snapshot_of_each_risk():
    columns = ["description", "category", "probability", "impact", "status", "mitigation_due_date"]
    snapshots = _read("risk_snapshots.csv").sort_values("snapshot_date")
    last = snapshots.drop_duplicates("risk_id", keep="last").set_index("risk_id").sort_index()
    register = _read("risk_register.csv").set_index("risk_id").sort_index()
    pd.testing.assert_frame_equal(last[columns], register[columns])


def test_a_risk_leaves_the_snapshots_only_by_being_closed():
    snapshots = _read("risk_snapshots.csv").sort_values("snapshot_date")
    last = snapshots.drop_duplicates("risk_id", keep="last")
    gone = last[last["snapshot_date"] < snapshots["snapshot_date"].max()]
    assert set(gone["status"]) == {"Closed"}


def test_change_log_matches_the_change_register():
    log, register = _read("change_log.csv"), _read("change_register.csv")
    pd.testing.assert_frame_equal(log[list(register.columns)], register)


def test_changes_are_numbered_in_the_order_they_were_raised():
    log = _read("change_log.csv")
    assert list(log.sort_values("date_raised")["change_id"]) == sorted(log["change_id"])


def test_freight_risks_are_closed_at_the_first_review_after_delivery():
    milestones = _read("milestones.csv").set_index("milestone")
    delivered = milestones.loc["Compressor Rotor Delivery"]
    assert delivered["date_type"] == "Actual"
    snapshots = _read("risk_snapshots.csv")
    for risk_id in ("R02", "R05"):
        rows = snapshots[snapshots["risk_id"] == risk_id]
        after = rows[rows["snapshot_date"] > delivered["current_date"]]
        assert list(after["status"]) == ["Closed"]


# --- the commentary against the engines --------------------------------------

def test_commentary_schedule_figures(results, commentary):
    comparison = results["sched"]["comparison"].set_index("activity_id")
    activities = _read("activities.csv").set_index("activity_id")
    text = commentary["Schedule"]
    assert comparison.loc["P1", "is_critical"]
    assert (f"took {activities.loc['P1', 'current_duration_days']} days against a baseline of "
            f"{activities.loc['P1', 'baseline_duration_days']}") in text
    finish = results["sched"]["current"].project_finish
    assert f"finishes {results['sched']['score']['slip_days']} days late, on {finish.day} {finish:%B}" in text
    assert f"SPI is down to {results['dash']['summary']['spi']:.2f}" in text

    ts = results["dash"]["ts"].set_index("period_label")
    shortfall = ts["planned_value_cum"] - ts["earned_value_cum"]
    built_in_may_and_june = shortfall["2026-06-01"] - shortfall["2026-04-01"]
    assert built_in_may_and_june > shortfall["2026-07-01"] / 2


def test_commentary_cost_figures(results, commentary):
    summary, text = results["dash"]["summary"], commentary["Cost"]
    assert f"CPI is {summary['cpi']:.2f}" in text
    assert f"a {engine.money(-summary['cv'])} overrun" in text

    ts = results["dash"]["ts"].set_index("period_label")
    april = ts.loc["2026-04-01"]
    assert f"already {engine.money(april['actual_cost_cum'] - april['earned_value_cum'])} over at the end of April" in text
    assert _read("milestones.csv").set_index("milestone").loc["Compressor Rotor Delivery", "planned_date"] == "2026-05-10"
    assert "10 May" in text


def test_commentary_attributes_only_the_freight_to_the_delay(results, commentary):
    changes = results["chg"]["changes"].set_index("change_id")
    approved = changes[changes["status"] == "Approved"]
    text = commentary["Change"]

    freight = approved["cost_impact"].idxmax()
    assert "air freight" in approved.loc[freight, "description"]
    assert f"({freight}, {engine.money(approved.loc[freight, 'cost_impact'])})" in text

    pending = changes[changes["status"] == "Pending"]
    assert list(pending.index) == ["CH05"]
    assert f"(CH05, {engine.money(pending.loc['CH05', 'cost_impact'])})" in text

    others = approved.drop(freight)
    assert len(approved) == 4 and len(others) == 3
    assert f"other three approved changes net to {engine.money(others['cost_impact'].sum())}" in text


def test_commentary_risk_figures(results, commentary):
    text = commentary["Risk"]
    snapshots = _read("risk_snapshots.csv")
    snapshots["score"] = snapshots["probability"] * snapshots["impact"]
    r01 = snapshots[snapshots["risk_id"] == "R01"].set_index("snapshot_date")
    assert list(r01.loc[["2026-03-01", "2026-04-01", "2026-05-01"], "score"]) == [12, 20, 20]
    assert "March at a score of 12" in text and "20 by April" in text and "still at 20 in May" in text
    assert r01.loc["2026-05-01", "mitigation_due_date"] < "2026-05-01"
    assert r01.loc["2026-06-01", "status"] == "Closed"

    trajectory = results["rsk"]["trajectory"]
    still_open = trajectory[trajectory["trend"] != "Closed/Resolved"]
    assert len(still_open) == results["rsk"]["counts"]["open"] == 3
    assert set(still_open["first_snapshot"].dt.month) == {6, 7}


# --- what the report leads with -----------------------------------------------

def test_risk_headline_is_exposure_not_the_composite_score(monkeypatch, tmp_path, capsys):
    """The report led with 83.3/100, which rested on one risk, while exposure had doubled."""
    monkeypatch.setattr(engine, "ASSETS_DIR", str(tmp_path))
    engine.main()
    out = capsys.readouterr().out
    assert "Trajectory Score" not in out
    assert "Trajectory Score" not in (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Open exposure: 18 -> 30 (+66.7%)" in out
    assert "Mitigations judged effective: 0 of 1" in out


def test_chart_names_activities_and_plots_costs_at_month_end(monkeypatch, tmp_path, results):
    monkeypatch.setattr(engine, "ASSETS_DIR", str(tmp_path))
    kept = []
    monkeypatch.setattr(engine.plt, "close", kept.append)
    engine.chart_integrated_summary(results["dash"], results["sched"], results["chg"], results["rsk"])
    cost, schedule = kept[0].axes[:2]
    actual = next(line for line in cost.lines if line.get_label() == "Actual (AC)")
    assert pd.Timestamp(actual.get_xdata()[-1]) == pd.Timestamp("2026-07-31")
    assert "Compressor Rotor Procurement" in [label.get_text() for label in schedule.get_yticklabels()]
