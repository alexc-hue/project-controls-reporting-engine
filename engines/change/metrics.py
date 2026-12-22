"""Change control metrics: cycle time, aging, and cumulative budget/schedule creep.

Vendored unchanged from github.com/alexc-hue/change-control-register
(src/metrics.py).

Deliberately does not roll up into a single opinionated "score" the way the
schedule health tool does: approved change cost isn't inherently bad (a lot
of it is legitimate client-driven scope growth), so collapsing cost/schedule
impact into a good/bad number would be misleading. This tool reports clear
descriptive metrics and flags instead.
"""

from __future__ import annotations

import pandas as pd

# A pending change open longer than this gets flagged. 30 days is the author's
# assumption; set it to your own change review cycle.
STALE_PENDING_DAYS = 30

# The statuses this tool counts. Matching ignores case and surrounding
# whitespace; any other status is kept as written.
STATUSES = ("Pending", "Approved", "Rejected")
_CANONICAL_STATUS = {status.casefold(): status for status in STATUSES}


def _tidy_status(value):
    if not isinstance(value, str):
        return value
    text = value.strip()
    return _CANONICAL_STATUS.get(text.casefold(), text)


def normalise_status(status: pd.Series) -> pd.Series:
    """Status labels with surrounding whitespace removed, and "pending",
    " Approved" and the like written as the canonical label, so a hand-typed
    variant is counted like the rest. Missing values stay missing."""
    return status.map(_tidy_status)


def _is_decided(df: pd.DataFrame) -> pd.Series:
    """A change is "decided" when it actually has a decision date, not merely
    whenever its status isn't "Pending", since that would also catch any other
    non-pending-but-undecided status (e.g. "Cancelled", "On Hold")."""
    return df["date_decided"].notna()


def load_change_log(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"change_id": str}, parse_dates=["date_raised", "date_decided"])
    df["status"] = normalise_status(df["status"])
    return df.sort_values("date_raised").reset_index(drop=True)


def _after(changes: pd.DataFrame, status_date: str) -> tuple[pd.Series, pd.Series]:
    """Which changes were raised after the status date, and which were raised
    by then but decided after it."""
    status_dt = pd.Timestamp(status_date)
    raised_later = changes["date_raised"] > status_dt
    return raised_later, (changes["date_decided"] > status_dt) & ~raised_later


def as_of(changes: pd.DataFrame, status_date: str) -> pd.DataFrame:
    """The log as it stood on the status date.

    A change raised after that date is left out. One decided after it had not
    been decided yet, so it is pending, with no decision date.
    """
    raised_later, decided_later = _after(changes, status_date)
    df = changes.copy()
    df.loc[decided_later, "status"] = "Pending"
    df.loc[decided_later, "date_decided"] = pd.NaT
    return df[~raised_later].reset_index(drop=True)


def data_notes(changes: pd.DataFrame, status_date: str) -> list[str]:
    """What the report left out, changed or couldn't count, one line for each,
    naming the changes. `changes` is the log as loaded, before as_of()."""
    raised_later, decided_later = _after(changes, status_date)
    log = as_of(changes, status_date)
    status = normalise_status(log["status"])
    checks = [
        (changes[raised_later], "raised after the status date, left out"),
        (changes[decided_later], "decided after the status date, counted as pending"),
        (log[~status.isin(STATUSES)], "with a status other than Pending, Approved or Rejected, not in those totals"),
        (log[(status == "Pending") & log["date_raised"].isna()], "pending with no raised date, so days open are unknown"),
        (log[log["cost_impact"].isna()], "with no cost impact recorded, counted as $0"),
        (log[log["schedule_impact_days"].isna()], "with no schedule impact recorded, counted as 0 days"),
    ]
    notes = []
    for rows, text in checks:
        if len(rows):
            ids = ["(no id)" if pd.isna(i) else str(i) for i in rows["change_id"]]
            more = f" and {len(ids) - 5} more" if len(ids) > 5 else ""
            notes.append(f"{len(ids)} change(s) {text} ({', '.join(ids[:5])}{more})")
    return notes


def add_cycle_and_aging(changes: pd.DataFrame, status_date: str) -> pd.DataFrame:
    """The log as of the status date (see as_of), with days to decide, days
    open and the stale flag."""
    df = as_of(changes, status_date)
    df["status"] = normalise_status(df["status"])
    status_dt = pd.Timestamp(status_date)

    decided = _is_decided(df)
    # Float NaN, not pd.NA, for "no value": pd.NA would make these object
    # columns, which compare and sum through slower, NA-rule-dependent paths.
    df["cycle_days"] = float("nan")
    df.loc[decided, "cycle_days"] = (df.loc[decided, "date_decided"] - df.loc[decided, "date_raised"]).dt.days

    pending = df["status"] == "Pending"
    df["days_open"] = float("nan")
    df.loc[pending, "days_open"] = (status_dt - df.loc[pending, "date_raised"]).dt.days
    df["is_stale"] = pending & (df["days_open"] > STALE_PENDING_DAYS)
    return df


def cumulative_impact(changes: pd.DataFrame) -> pd.DataFrame:
    """Approved changes only, ordered by decision date, with running totals.

    The schedule total is a sum of each change's own estimate, not a time
    impact analysis. A blank impact adds nothing (see data_notes)."""
    approved = changes[normalise_status(changes["status"]) == "Approved"].sort_values("date_decided").copy()
    approved["cum_cost"] = approved["cost_impact"].fillna(0).cumsum()
    approved["cum_schedule_days"] = approved["schedule_impact_days"].fillna(0).cumsum()
    return approved


def summary_stats(changes: pd.DataFrame) -> dict:
    status = normalise_status(changes["status"])
    approved = changes[status == "Approved"]
    rejected = changes[status == "Rejected"]
    pending = changes[status == "Pending"]
    # Same _is_decided() definition used in add_cycle_and_aging.
    decided = changes[_is_decided(changes)]

    # approval_rate_pct's numerator has to be a subset of its denominator (both
    # "decided"), or an "Approved" row with no decision date would count in
    # the numerator without ever counting in "decided", pushing the rate past
    # 100%. Surfaced separately too, since an approved change missing its
    # decision date is itself a data-quality issue worth flagging, not just
    # something to quietly work around.
    approved_decided = approved[_is_decided(approved)]
    approved_missing_decision_date = len(approved) - len(approved_decided)

    approval_rate = len(approved_decided) / len(decided) * 100 if len(decided) else float("nan")
    cycle_values = decided["cycle_days"].dropna().astype(float)
    avg_cycle_days = cycle_values.mean() if len(cycle_values) else float("nan")

    return {
        "total_changes": len(changes),
        "approved_count": len(approved),
        "rejected_count": len(rejected),
        "pending_count": len(pending),
        "stale_pending_count": int(changes["is_stale"].sum()),
        "approved_missing_decision_date": approved_missing_decision_date,
        "approval_rate_pct": round(approval_rate, 1) if pd.notna(approval_rate) else None,
        "avg_cycle_days": round(avg_cycle_days, 1) if pd.notna(avg_cycle_days) else None,
        "approved_cost_impact": approved["cost_impact"].sum(),
        "approved_schedule_days": int(round(approved["schedule_impact_days"].sum())),
        "pending_cost_exposure": pending["cost_impact"].sum(),
        "pending_schedule_exposure_days": int(round(pending["schedule_impact_days"].sum())),
    }
