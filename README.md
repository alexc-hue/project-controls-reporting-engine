# Project Controls Reporting Engine

![CI](https://github.com/alexc-hue/project-controls-reporting-engine/actions/workflows/tests.yml/badge.svg) [![codecov](https://codecov.io/gh/alexc-hue/project-controls-reporting-engine/graph/badge.svg)](https://codecov.io/gh/alexc-hue/project-controls-reporting-engine) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) ![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)

Composes the four tools in the project-controls toolkit, EVM dashboard,
schedule health, change control, and risk trend, against one consistent
programme, and produces a single integrated status report showing how the
four disciplines' independent findings relate to each other.

The project-controls toolkit is six tools:
[project-controls-dashboard](https://github.com/alexc-hue/project-controls-dashboard),
[schedule-health-analyzer](https://github.com/alexc-hue/schedule-health-analyzer),
[change-control-register](https://github.com/alexc-hue/change-control-register),
[risk-trend-tracker](https://github.com/alexc-hue/risk-trend-tracker),
**project-controls-reporting-engine** (this repo),
[recovery-scenario-planner](https://github.com/alexc-hue/recovery-scenario-planner).
Two separate practice models apply the same methods to data center
delivery, on synthetic data:
[commissioning-readiness-gate](https://github.com/alexc-hue/commissioning-readiness-gate),
[facility-status-digital-twin](https://github.com/alexc-hue/facility-status-digital-twin).

![Integrated summary](assets/integrated_summary.png)

## Problem

Each tool in the toolkit answers its own question well: is the cost/schedule
picture healthy, is the schedule itself healthy, is the change log under
control, is risk exposure improving. What none of them answers alone is
whether those four answers are actually telling the same story. A programme
can show a schedule slip, a cost variance, some approved changes, and a
worsening risk in the same reporting period and still get presented as four
unrelated line items in four separate meetings, when they're often one
underlying problem seen from four angles.

## Approach

- Import each tool's existing metrics module unchanged (vendored under
  `engines/`, see Implementation) and run all four against **one shared
  fictional programme** instead of each tool's own separate demo scenario.
- Print a consolidated status report: EVM headline, Schedule Health Score,
  change control summary, and Risk Trajectory Score, side by side.
- Add one "Integrated Observations" section that states, in plain language,
  what the four independent computations agree on, without introducing any
  new predictive or causal model. It's factual juxtaposition of real
  computed numbers, not a forecast of how one discipline's number causes
  another's.

The sample programme is a fictional LNG compressor station retrofit where a
single root cause, a long-lead compressor rotor procurement delay, is
traceable independently through all four tools: it drives the schedule's
30-day slip, shows up in the EVM cost variance from the resulting expedited
freight, appears as the change register's largest approved cost item, and
was flagged as an escalating risk before the rotor missed its baseline date.

## Implementation

Built in Python, and deliberately reuses rather than reimplements: the
`engines/` folder holds the exact same `metrics.py` (and `cpm.py`) modules
already published in the four standalone tools, copied unchanged so this
repo is self-contained and runnable without cloning the other four
alongside it. No new EVM, CPM, change-tracking, or risk-scoring logic
exists anywhere in this repo, the only new code is the orchestration script
that calls all four, a small chart-style/formatting layer also used elsewhere
in the toolkit, and the one unified dataset that feeds them consistently.

Each copy is listed in `engines/VENDORED.json` with the source commit it came
from. The tests check that no copy has been edited here, and a separate CI job
(on every push and weekly) checks that no source has moved on since.

## Result

```
====================================================================
INTEGRATED PROGRAMME STATUS REPORT
Thornmere LNG Compressor Station Retrofit, as of 2026-08-01
====================================================================

COST / EVM (dashboard engine)
  SPI 0.85  CPI 0.91  EAC (original scope) $2,637,363  VAC -$237,363
  SPI-based forecast finish: 2026-09-10   Revised budget (BAC + approved changes): $2,457,000

SCHEDULE (schedule health engine)
  Schedule Health Score: 38.3/100  Slip: +30d  Critical/near-critical: 66.7%

CHANGE CONTROL (change engine)
  Approved: $57,000  (-5d)   Pending: $22,000   Stale pending: 0

RISK (risk trend engine)
  Risk Trajectory Score: 83.3/100  Effective mitigations: 2/3
  Exposure change: +0.0% (shared-risk basis for the score above; raw incl. register churn: +111.1%)
```

This block is checked in CI against what the script actually prints (see `tests/test_readme_result.py`), so it can't quietly fall out of date.

Followed by the Integrated Observations section connecting the four
findings to the same root cause. A saved copy is generated alongside the
chart: see [assets/report.md](assets/report.md).

## Screenshots

**Four disciplines, one programme:** cost/EVM, current schedule by
criticality, cumulative approved change cost, and portfolio risk exposure,
all computed from the same underlying story.

![Integrated summary](assets/integrated_summary.png)

## Limitations

- This is composition, not new analysis: every number here is produced by
  one of the four existing tools' unmodified logic. If a discipline's
  standalone tool has a limitation (see its own README), that limitation
  carries through here too.
- The "Integrated Observations" are a written, human-composed narrative
  connecting the four results, not an automated root-cause-detection
  algorithm. It doesn't scale to a programme where the four disciplines
  don't share an obvious common cause, that would need real correlation
  analysis, which this deliberately doesn't attempt.
- One unified dataset drives all four engines; a real deployment would need
  this fed from each tool's actual system of record (P6/MS Project, the
  cost/ERP system, the RAID log, the change register) rather than one set
  of hand-authored CSVs.
- Size-tested with `benchmarks/size_test.py` on a 2018 laptop (Intel
  i7-8750H, Python 3.14), single runs, so treat the numbers as a guide: with
  every register at 1,000 rows the integrated report takes about 3 seconds,
  at 10,000 rows about 30 seconds, at 20,000 rows about 35. Each engine
  keeps its standalone tool's limits.

## What I learned

The hard part of this build wasn't writing new logic, there isn't any, it
was designing one dataset that stays numerically honest across four
different schemas at once: an aggregated monthly EVM timeseries, an
activity-level CPM network, a change log, and a risk panel, all describing
the same 30-day schedule slip and its downstream cost, change, and risk
consequences without any of the four disagreeing with each other. That
turned out to be a more realistic simulation of "does your data actually
add up across your reporting" than anything in the four standalone tools,
which is arguably the actual point of a reporting engine like this one.

## Run it

```bash
pip install -r requirements.txt
python reporting_engine.py
```

Swap in your own `data/*.csv` files (same schemas as the four standalone
tools, see their READMEs) describing one real programme to point this at
it. All four engines will run against whatever story the data actually
tells. The `BAC`/`PROJECT_START`/`STATUS_DATE` constants near the top of
`reporting_engine.py` are this fictional programme's assumptions too, not
read from the CSVs, so update those by hand as well. The planned finish used
for the SPI forecast is not a constant: it is the baseline CPM finish
computed from `activities.csv`.

To see how it copes with bigger generated registers, run `python
benchmarks/size_test.py`. It prints run time and peak memory at each size.
It's a hand-run check, not part of the test suite; measured numbers are
under Limitations.
