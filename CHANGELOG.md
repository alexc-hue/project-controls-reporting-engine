# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and version numbers
follow [Semantic Versioning](https://semver.org/).

## [1.2.6] - 2026-12-10

Wording release. Two lines of the integrated report changed; no number or score changed.

### Changed

- The EVM line in the console report and `assets/report.md` now reads "EAC (original scope)". The
  EAC is BAC/CPI on the original budget and is printed next to the revised budget that includes
  approved changes; the label keeps the two from being read as the same basis.
- The schedule observation no longer says 66.7% of activities are critical or near-critical "as a
  direct result" of the rotor delay. That share counts finished activities too, so the sentence now
  states it as a share of the current schedule, finished activities included.

## [1.2.5] - 2026-12-10

Documentation release: README wording only. No code or output changed.

### Fixed

- The README no longer says the chart-style/formatting layer is "shared with the other five repos".
  The chart style is in more repos than that and the formatting helper in fewer, so no count is
  given.

## [1.2.4] - 2026-12-10

Correction release. One sentence in the integrated report changed; no number or score changed.

### Changed

- The risk observation said R01's mitigation had closed. The risk register never marks R01 Closed:
  it stays Mitigating at the higher rating and then drops out. The sentence in the console report and
  `assets/report.md`, and the matching README line, now say what the data shows.
- Re-vendored the engines from project-controls-dashboard 1.2.3, change-control-register 1.2.3,
  risk-trend-tracker 1.2.2 and schedule-health-analyzer 1.2.3 (docstrings and comments only).
- `apply_chrome()`'s docstring no longer says it sets gridlines, and the `chart_style.py` header no
  longer gives an out-of-date repo count. The chart core test pins the new fingerprint.
- Tidied comments, docstrings and the benchmark description.

## [1.2.3] - 2026-11-27

Maintenance release. No number changed; only the name of the fictional sample programme.

### Changed

- The fictional sample programme is now the Thornmere LNG Compressor Station Retrofit. The old
  sample name matched the name of a real gas pipeline project, so the report headline, the chart
  title, the README result block, `assets/report.md` and `assets/integrated_summary.png` use the
  new name. The sample data and every figure are unchanged.

## [1.2.2] - 2026-11-23

Bug-fix release. The console report, `assets/report.md` and the chart are unchanged on the sample
data.

### Fixed

- The planned finish for the SPI forecast was a hand-typed `PLANNED_FINISH` constant that only
  happened to equal the baseline CPM finish. Editing one without the other silently moved the
  forecast. The constant is gone: the schedule engine now runs first and its baseline finish is
  passed to the dashboard engine, so `run_dashboard_engine` takes the planned finish as an argument.
- `_run_engine` now also turns a `ValueError` (a cycle or blank duration in the CPM, no EVM
  actuals yet) into a named error instead of a raw traceback.

### Changed

- Re-vendored the engines from schedule-health-analyzer 1.2.2 (`engines/schedule/cpm.py`),
  change-control-register 1.2.2 (`engines/change/metrics.py`) and project-controls-dashboard 1.2.2
  (`engines/dashboard/metrics.py`, `engines/formatting.py`). `engines/VENDORED.json` records the
  new source commits.
- README: the "point this at your own data" note no longer lists `PLANNED_FINISH`.

### Added

- Tests for both fixes.

## [1.2.1] - 2026-11-12

Maintenance release. The only output change is the punctuation of the report headline and chart title.

### Changed

- The report headline reads "<programme name>, as of <date>", and the chart title uses a colon,
  where both had a long dash. `assets/report.md` and
  `assets/integrated_summary.png` are regenerated. No number changed.
- `pytest>=9.0.3` in `requirements-dev.txt` (was `>=7.0`).
- CI runs the tests on Python 3.11, 3.12, 3.13 and 3.14 (was 3.11 and 3.12).
- CI actions are updated (checkout v7.0.1, setup-python v7.1.0, codecov-action v7.1.1) and pinned
  to commit SHAs, not tags.
- README: the list of related repos is the same in all eight repos now. It names the six toolkit
  tools, then the two data center practice models separately.
- README: long dashes replaced with plain punctuation.
- `.gitignore` also covers `.env` files, ruff and coverage caches, build output and editor folders.

## [1.2.0] - 2026-09-28

Performance at larger sizes. Output is unchanged: the console report and report.md are byte-identical to the previous release on the sample data and on generated inputs, and the integrated chart renders pixel-identical, so no committed image changed.

### Added

- `benchmarks/size_test.py`, a hand-run size test: generates bigger inputs, runs the tool end to end
  and prints run time and peak memory. Not part of CI or the test suite.
- Measured size-test numbers in the README's Limitations section.

### Changed

- The vendored CPM engine re-copied from schedule-health-analyzer for its single-pass network
  ordering (same order, same results).
- The vendored risk engine re-copied from risk-trend-tracker for its per-risk rewrite (same
  results).
- The integrated chart's schedule panel is drawn in one call instead of one per activity
  (pixel-identical). 10,000 rows per register went from about 40 to about 28 seconds.

## [1.1.0] - 2026-09-28

Checks and tests only. The tool's output is unchanged.

### Added

- A test that runs `reporting_engine.py` end to end on the sample data and checks the README's Result block against what it actually prints, so the README can't drift from the code.
- A check that the committed `assets/report.md` is exactly what the script regenerates.
- `engines/VENDORED.json`, recording the source repo, file and commit each vendored engine came from, plus `scripts/vendored.py` to check the copies.
- A test that fails if a vendored engine is edited here without being re-vendored from its source.
- A CI job, on every push and weekly, that checks the vendored engines against their sources on GitHub.
- A test that pins the chart colors and styling shared across all six toolkit repos.
- ruff linting, run locally from `ruff.toml` and as its own CI job.
- CI now tests on Python 3.11 and 3.12, matching the "Python 3.11+" badge.
- `.gitattributes` keeps line endings consistent (LF) on every OS.

### Changed

- Import ordering and two placeholder-free f-strings in `reporting_engine.py`, from the new lint rules. No behaviour change.

## [1.0.0] - 2026-09-13

First tagged release, marking the state of the repo before this changelog started. Runs the EVM, schedule health, change control and risk trend engines against one shared programme and composes a single integrated status report. Includes the fixes from code review, a pytest suite and CI.

[1.2.6]: https://github.com/alexc-hue/project-controls-reporting-engine/compare/v1.2.5...v1.2.6
[1.2.5]: https://github.com/alexc-hue/project-controls-reporting-engine/compare/v1.2.4...v1.2.5
[1.2.4]: https://github.com/alexc-hue/project-controls-reporting-engine/compare/v1.2.3...v1.2.4
[1.2.3]: https://github.com/alexc-hue/project-controls-reporting-engine/compare/v1.2.2...v1.2.3
[1.2.2]: https://github.com/alexc-hue/project-controls-reporting-engine/compare/v1.2.1...v1.2.2
[1.2.1]: https://github.com/alexc-hue/project-controls-reporting-engine/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/alexc-hue/project-controls-reporting-engine/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/alexc-hue/project-controls-reporting-engine/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/alexc-hue/project-controls-reporting-engine/releases/tag/v1.0.0
