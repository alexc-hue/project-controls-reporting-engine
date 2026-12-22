"""Tests for reporting_engine.py.

engines/ holds vendored copies of modules tested in their own repos, so this
file covers what is specific to this repo: _run_engine's error wrapping (a
missing file or column becomes a clear, named SystemExit), the hand-written
commentary, and one smoke test per engine wrapper against the sample data.
tests/test_sample_data.py checks the sample data and the commentary agree.
"""

from __future__ import annotations

import shutil

import pandas as pd
import pytest

import reporting_engine as engine

# --- _run_engine error-wrapping ---------------------------------------------

def test_run_engine_returns_result_on_success():
    result = engine._run_engine("dashboard", "some.csv", lambda: {"a": 1})
    assert result == {"a": 1}


def test_run_engine_wraps_file_not_found_as_named_system_exit():
    def boom():
        raise FileNotFoundError(2, "No such file or directory", "cost_schedule_timeseries.csv")

    with pytest.raises(SystemExit) as exc_info:
        engine._run_engine("dashboard", "cost_schedule_timeseries.csv", boom)
    message = str(exc_info.value)
    assert "dashboard" in message
    assert "cost_schedule_timeseries.csv" in message


def test_run_engine_wraps_key_error_as_named_system_exit():
    def boom():
        raise KeyError("earned_value_cum")

    with pytest.raises(SystemExit) as exc_info:
        engine._run_engine("dashboard", "cost_schedule_timeseries.csv", boom)
    message = str(exc_info.value)
    assert "dashboard" in message
    assert "earned_value_cum" in message


# --- commentary -------------------------------------------------------------

def test_commentary_is_read_as_labelled_paragraphs(monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "DATA_DIR", str(tmp_path))
    (tmp_path / "commentary.txt").write_text(
        "# a comment\n\nCost: over by $10: see log\nno label here\n", encoding="utf-8")
    assert engine.load_commentary() == [("Cost", "over by $10: see log"), ("Note", "no label here")]


def test_no_commentary_file_means_no_commentary_section(monkeypatch, tmp_path, capsys):
    """The root cause used to be fixed text in the code: with the rotor on time
    the report still blamed it for "+30 days" and an "entire 0-day slip"."""
    monkeypatch.setattr(engine, "ASSETS_DIR", str(tmp_path))
    monkeypatch.setattr(engine, "COMMENTARY_FILE", "not-there.txt")
    engine.main()
    out = capsys.readouterr().out
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    for text in (out, report):
        assert "Written by hand" not in text
        assert "rotor" not in text.lower()


# --- smoke tests: each engine wrapper against the repo's own sample data ---

def test_run_dashboard_engine_smoke():
    result = engine.run_dashboard_engine(engine.run_schedule_engine()["baseline"].project_finish)
    assert set(result.keys()) == {
        "ts", "milestones", "risks", "changes", "summary", "forecast_finish", "change_summary",
    }
    assert "spi" in result["summary"]


def test_run_schedule_engine_smoke():
    result = engine.run_schedule_engine()
    assert set(result.keys()) == {"baseline", "current", "comparison", "score"}
    assert "total_score" in result["score"]


def test_run_change_engine_smoke():
    result = engine.run_change_engine()
    assert set(result.keys()) == {"changes", "cum", "stats", "notes"}
    assert "approval_rate_pct" in result["stats"]


def test_run_risk_engine_smoke():
    result = engine.run_risk_engine()
    assert set(result.keys()) == {"exposure_trend", "trajectory", "effectiveness", "score", "counts"}
    assert "total_score" in result["score"]


# --- 1.2.2 -------------------------------------------------------------------

def test_run_engine_wraps_value_error_as_named_system_exit():
    """A cycle or blank duration in CPM, or no EVM actuals yet, used to escape
    as a raw traceback."""
    def boom():
        raise ValueError("Cycle detected in activity network (activities on or behind it: A, B).")

    with pytest.raises(SystemExit) as exc_info:
        engine._run_engine("schedule", "activities.csv", boom)
    message = str(exc_info.value)
    assert "schedule" in message
    assert "Cycle detected" in message
    assert "activities.csv" in message


def test_dashboard_forecast_uses_the_baseline_cpm_finish():
    """The planned finish used to be typed by hand next to the CPM that computes
    it, so editing one silently left the SPI forecast on a stale date."""
    baseline_finish = engine.run_schedule_engine()["baseline"].project_finish
    dash = engine.run_dashboard_engine(baseline_finish)
    expected = engine.dash_metrics.forecast_completion_date(
        dash["summary"]["spi"], engine.PROJECT_START, baseline_finish
    )
    assert dash["forecast_finish"] == expected

    later = engine.run_dashboard_engine(baseline_finish + pd.Timedelta(days=30))
    assert later["forecast_finish"] > dash["forecast_finish"]
    assert not hasattr(engine, "PLANNED_FINISH")


# --- 1.3.1 -------------------------------------------------------------------

def test_a_change_approved_after_the_status_date_is_pending_and_named(monkeypatch, tmp_path, capsys):
    """It used to count as approved in a report dated before the approval."""
    data = tmp_path / "data"
    shutil.copytree(engine.DATA_DIR, data)
    with open(data / "change_log.csv", "a", encoding="utf-8") as f:
        f.write("CH06,Late approval,Scope,50000,10,2026-07-20,Approved,2026-08-10\n")
    monkeypatch.setattr(engine, "DATA_DIR", str(data))
    monkeypatch.setattr(engine, "ASSETS_DIR", str(tmp_path))
    engine.main()
    out = capsys.readouterr().out
    note = "1 change(s) decided after the status date, counted as pending (CH06)"
    assert "Approved: $57,000" in out and "Pending: $72,000" in out
    assert note in out
    assert note in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_the_sample_change_log_needs_no_data_notes():
    assert engine.run_change_engine()["notes"] == []
