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
A separate practice model applies the same methods to data center
delivery, on synthetic data:
[commissioning-readiness-gate](https://github.com/alexc-hue/commissioning-readiness-gate).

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
  change control summary, and open risk exposure, side by side.
- Print a commentary under the figures that says what the four results have in
  common and what they don't. It is written by hand, in
  `data/commentary.txt`, and labelled that way in the report. The tests check
  the figures it quotes against what the engines compute.

The sample programme is a fictional LNG compressor station retrofit where the
compressor rotor arrives 30 days late. That delay can be followed through three
of the four tools: it drives the schedule's 30-day slip and most of the drop in
SPI, it led to the change register's largest approved cost item (air freight),
and the risk behind it was escalating before the rotor missed its baseline
date. The cost overrun is a separate problem. Cost was already over before that
date, and the freight isn't in it, because change costs are held outside actual
cost. Seeing which findings share a cause, and which one doesn't, is the reason
to put the four side by side.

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
  SPI-based finish, a cross-check: 2026-09-10   Revised budget (BAC + approved changes): $2,457,000

SCHEDULE (schedule health engine)
  Forecast finish: 2026-09-02 (+30d)  Schedule Health Score: 38.3/100  Critical/near-critical: 66.7%

CHANGE CONTROL (change engine)
  Approved: $57,000  (-5d, sum of individual estimates)   Pending: $22,000   Stale pending: 0

RISK (risk trend engine)
  Open exposure: 18 -> 30 (+66.7%), first to latest snapshot
  Open risks: 3, of which raised since the first snapshot: 3   Closed: 3
  Mitigations judged effective: 0 of 1 old enough to judge
```

This block is checked in CI against what the script actually prints (see `tests/test_readme_result.py`), so it can't quietly fall out of date.

Followed by the commentary, which traces three of the four findings to the
rotor and says why the cost overrun isn't one of them. A saved copy is
generated alongside the chart: see [assets/report.md](assets/report.md).

## Screenshots

**Four disciplines, one programme:** cost/EVM, current schedule by
criticality, cumulative approved change cost, and open risk exposure,
all computed from the same sample programme.

![Integrated summary](assets/integrated_summary.png)

## Limitations

- This is composition, not new analysis: every number here is produced by
  one of the four existing tools' unmodified logic. If a discipline's
  standalone tool has a limitation (see its own README), that limitation
  carries through here too.
- The commentary is written by a person, not produced by a root-cause
  algorithm. It describes the sample programme only, so rewrite
  `data/commentary.txt` or delete it when you use your own data. Without the
  file, the report prints the figures alone.
- Actual cost covers the original scope only. Change costs, approved or
  pending, are not in it, so CPI and EAC don't include the air freight.
- The change days (-5) are a plain sum of each change's own estimate, not a
  time impact analysis. The 30-day slip comes from the schedule network.
- The revised budget comes from `data/change_register.csv`, which has no
  decision dates. If `data/change_log.csv` has a decision after the status
  date, the report counts that change as pending and says so, but the
  revised budget still follows the register. Keep the two files in step.
- The risk tracker's 0-100 trajectory score isn't shown. It needs risks that
  are open in both the first and latest snapshots, and this programme has none
  left: all three open risks were raised later.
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
the same 30-day schedule slip and what followed from it. Up to version 1.2
they didn't fully agree: the risk history never closed a risk the register
had closed, and two freight risks stayed open after the freight had arrived.
The tests now check the files against each other. "Does your data actually add
up across your reporting" is arguably the actual point of a reporting engine
like this one.

## Run it

```bash
pip install -r requirements.txt
python reporting_engine.py
```

Swap in your own `data/*.csv` files (same schemas as the four standalone
tools, see their READMEs) describing one real programme to point this at
it, and rewrite or delete `data/commentary.txt`, which is about the sample.
All four engines will run against whatever story the data actually
tells. The `BAC`/`PROJECT_START`/`STATUS_DATE` constants near the top of
`reporting_engine.py` are this fictional programme's assumptions too, not
read from the CSVs, so update those by hand as well. The planned finish used
for the SPI forecast is not a constant: it is the baseline CPM finish
computed from `activities.csv`.

To see how it copes with bigger generated registers, run `python
benchmarks/size_test.py`. It prints run time and peak memory at each size.
It's a hand-run check, not part of the test suite; measured numbers are
under Limitations.
