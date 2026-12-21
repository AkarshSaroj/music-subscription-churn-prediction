"""Turn a user's SHAP values into plain-English churn reasons ("reason codes").

Used by notebooks/07_explanations.ipynb and the Streamlit copilot (app/). Each model feature maps to
a reason family and a sentence template that reads the user's own value. Only features that push
risk UP (positive SHAP) become reasons. Features from the same family are merged so a user never
gets two near-identical reasons. docs/reason_codes.md is generated from REASONS by
`python scripts/reason_codes.py`.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np


def _num(v, nd=0):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return "unknown"
    if math.isnan(f):
        return "unknown"
    return f"{f:,.{nd}f}"


def _days(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _expiry(v):
    d = _days(v)
    if d is None:
        return "No valid plan expiry date on record"
    if d < 0:
        return f"Plan already expired {abs(d):.0f} days before the month began"
    return f"Plan expires {d:.0f} days into the month"


def _last_active(v):
    d = _days(v)
    if d is None or d >= 999:
        return "No listening at all in the last 12 months"
    return f"Last listened {d:.0f} days ago"


# feature -> (family, label shown in charts, sentence template taking the user's value)
REASONS = {
    # payments and renewal
    "last_auto_renew": ("Auto-renew off", "Auto-renew on last payment",
                        lambda v: "Auto-renew is OFF, so the plan ends unless they pay again by hand"
                        if _days(v) == 0 else "Auto-renew status on last payment"),
    "auto_renew_share": ("Auto-renew off", "Share of payments on auto-renew",
                         lambda v: f"Only {float(v):.0%} of past payments were on auto-renew" if _days(v) is not None else "Rarely uses auto-renew"),
    "last_is_cancel": ("Recently cancelled", "Last action was a cancellation",
                       lambda v: "Their last action was cancelling the subscription" if _days(v) == 1 else "Cancellation status"),
    "cancel_count_total": ("Recently cancelled", "Cancellations (all time)", lambda v: f"Has cancelled {_num(v)} times before"),
    "cancel_count_6m": ("Recently cancelled", "Cancellations (6 months)", lambda v: f"Cancelled {_num(v)} times in the last 6 months"),
    "cancel_count_12m": ("Recently cancelled", "Cancellations (12 months)", lambda v: f"Cancelled {_num(v)} times in the last 12 months"),
    "last_payment_method": ("Payment method", "Payment method", lambda v: f"Pays with method {v}, which has high churn"),
    "payment_group": ("Payment method", "Payment method group", lambda v: f"Payment method group '{v}' has high churn"),
    "distinct_payment_methods": ("Payment method", "Payment methods used", lambda v: f"Has switched between {_num(v)} payment methods"),
    # plan and expiry
    "days_to_last_expiry": ("Plan timing", "Days to plan expiry", _expiry),
    "days_to_max_expiry": ("Plan timing", "Days to latest expiry", _expiry),
    "last_plan_days": ("Plan timing", "Plan length (days)", lambda v: f"On a {_num(v)}-day plan"),
    # payment history
    "tx_count_total": ("Thin payment history", "Payments (all time)", lambda v: f"Only {_num(v)} payments on record"),
    "tx_count_6m": ("Thin payment history", "Payments (6 months)", lambda v: f"Only {_num(v)} payments in the last 6 months"),
    "tx_count_12m": ("Thin payment history", "Payments (12 months)", lambda v: f"Only {_num(v)} payments in the last 12 months"),
    "days_since_last_tx": ("Thin payment history", "Days since last payment", lambda v: f"Last payment was {_num(v)} days ago"),
    "renewals_after_gap": ("Thin payment history", "Returns after a lapse", lambda v: f"Has lapsed and come back {_num(v)} times"),
    "distinct_plan_lengths": ("Thin payment history", "Plan lengths tried", lambda v: f"Has tried {_num(v)} different plan lengths"),
    "no_tx_history": ("Thin payment history", "No payment history", lambda v: "No payment history before this month"),
    # tenure
    "tenure_days": ("New subscriber", "Days since first payment", lambda v: f"Paying subscriber for only {_num(v)} days"),
    "days_since_registration": ("New subscriber", "Days since registration", lambda v: f"Registered {_num(v)} days ago"),
    # price
    "last_paid_inr": ("Price", "Amount last paid (Rs)", lambda v: f"Last paid Rs {_num(v)}"),
    "last_list_price_inr": ("Price", "List price (Rs)", lambda v: f"Plan list price is Rs {_num(v)}"),
    "last_discount": ("Price", "On a discount", lambda v: "Was on a discounted price" if _days(v) == 1 else "Paid full price"),
    "last_discount_inr": ("Price", "Discount (Rs)", lambda v: f"Discount of Rs {_num(v)} on last payment"),
    "avg_paid_inr": ("Price", "Average paid (Rs)", lambda v: f"Pays Rs {_num(v)} on average"),
    "price_changes": ("Price", "Price changes", lambda v: f"Price paid has changed {_num(v)} times"),
    # listening
    "days_since_last_active": ("Listening dropped", "Days since last listened", _last_active),
    "active_days_1m": ("Listening dropped", "Active days last month", lambda v: f"Listened on only {_num(v)} days last month"),
    "active_days_3m": ("Listening dropped", "Active days (3 months)", lambda v: f"Listened on {_num(v)} days in the last 3 months"),
    "active_days_6m": ("Listening dropped", "Active days (6 months)", lambda v: f"Listened on {_num(v)} days in the last 6 months"),
    "active_months_6m": ("Listening dropped", "Active months (of 6)", lambda v: f"Active in only {_num(v)} of the last 6 months"),
    "no_logs_6m": ("Listening dropped", "No listening in 6 months", lambda v: "No listening at all in the last 6 months"),
    "hours_trend": ("Listening dropped", "Hours vs prior 3 months", lambda v: f"Listening hours at {float(v):.0%} of their usual level" if _days(v) is not None else "Listening trend unknown"),
    "active_days_trend": ("Listening dropped", "Active-day trend", lambda v: f"Active days changed by {_num(v, 1)} vs their usual month"),
    "songs_1m": ("Listening dropped", "Songs last month", lambda v: f"Played {_num(v)} songs last month"),
    "songs_3m": ("Listening dropped", "Songs (3 months)", lambda v: f"Played {_num(v)} songs in the last 3 months"),
    "songs_6m": ("Listening dropped", "Songs (6 months)", lambda v: f"Played {_num(v)} songs in the last 6 months"),
    "hours_1m": ("Listening dropped", "Hours last month", lambda v: f"Listened {_num(v, 1)} hours last month"),
    "hours_3m": ("Listening dropped", "Hours (3 months)", lambda v: f"Listened {_num(v, 1)} hours in the last 3 months"),
    "hours_6m": ("Listening dropped", "Hours (6 months)", lambda v: f"Listened {_num(v, 1)} hours in the last 6 months"),
    "unique_songs_1m": ("Listening dropped", "Unique songs last month", lambda v: f"Only {_num(v)} unique songs last month"),
    "unique_songs_3m": ("Listening dropped", "Unique songs (3 months)", lambda v: f"{_num(v)} unique songs in the last 3 months"),
    "unique_songs_6m": ("Listening dropped", "Unique songs (6 months)", lambda v: f"{_num(v)} unique songs in the last 6 months"),
    "completion_1m": ("Listening quality", "Completion rate last month", lambda v: f"Finishes only {float(v):.0%} of songs" if _days(v) is not None else "No completed songs last month"),
    "completion_3m": ("Listening quality", "Completion rate (3 months)", lambda v: f"Finishes {float(v):.0%} of songs (3 months)" if _days(v) is not None else "No songs in 3 months"),
    "completion_6m": ("Listening quality", "Completion rate (6 months)", lambda v: f"Finishes {float(v):.0%} of songs (6 months)" if _days(v) is not None else "No songs in 6 months"),
    "skip_share_1m": ("Listening quality", "Skip share last month", lambda v: f"Skips {float(v):.0%} of songs early" if _days(v) is not None else "No songs last month"),
    "skip_share_3m": ("Listening quality", "Skip share (3 months)", lambda v: f"Skips {float(v):.0%} of songs early (3 months)" if _days(v) is not None else "No songs in 3 months"),
    "skip_share_6m": ("Listening quality", "Skip share (6 months)", lambda v: f"Skips {float(v):.0%} of songs early (6 months)" if _days(v) is not None else "No songs in 6 months"),
    # profile
    "city": ("Profile", "City", lambda v: f"Lives in city {v}, which has higher churn"),
    "registered_via": ("Profile", "Sign-up channel", lambda v: f"Signed up via channel {v}, which has higher churn"),
    "age": ("Profile", "Age", lambda v: f"Age {_num(v)}" if _days(v) is not None else "Age not given"),
    "gender": ("Profile", "Gender", lambda v: f"Gender: {v}"),
    "missing_member": ("Profile", "Not in member table", lambda v: "No member profile on record"),
}


def label(feature: str) -> str:
    return REASONS.get(feature, (feature, feature, None))[1]


def family(feature: str) -> str:
    return REASONS.get(feature, ("Other", feature, None))[0]


def top_reasons(shap_row, values: dict, features, k: int = 3):
    """Top-k reasons for one user: [(family, sentence, feature, shap)], one per family, positive SHAP only."""
    order = np.argsort(-np.asarray(shap_row))
    out, seen = [], set()
    for i in order:
        s = float(shap_row[i])
        if s <= 0 or len(out) == k:
            break
        f = features[i]
        fam, _, tmpl = REASONS.get(f, ("Other", f, lambda v: f"{f} = {v}"))
        if fam in seen:
            continue
        seen.add(fam)
        try:
            text = tmpl(values.get(f))
        except Exception:
            text = label(f)
        out.append((fam, text, f, s))
    return out


def write_doc(path: Path):
    rows = ["| Feature | Reason family | Chart label | Example sentence |", "|---|---|---|---|"]
    examples = {"last_auto_renew": 0, "auto_renew_share": 0.25, "last_is_cancel": 1, "last_payment_method": "38",
                "days_to_last_expiry": -6, "days_since_last_active": 21, "hours_trend": 0.4, "tenure_days": 45,
                "completion_1m": 0.55, "skip_share_1m": 0.3, "city": "5", "registered_via": "4", "gender": "male",
                "payment_group": "method 38", "age": 24}
    for f, (fam, lab, tmpl) in REASONS.items():
        v = examples.get(f, 2)
        rows.append(f"| `{f}` | {fam} | {lab} | {tmpl(v)} |")
    path.write_text(
        "# Reason codes: from SHAP values to plain-English reasons\n\n"
        "Generated by `scripts/reason_codes.py` (the code is the source of truth).\n\n"
        "**How it works.** For each user, the model's SHAP values say how much each feature pushed the churn "
        "risk up or down compared with an average user. We sort features by SHAP value, keep only those that "
        "push risk **up**, and keep at most one per *reason family*, so a user never gets "
        "\"auto-renew off\" twice in different words. The top 3 become the user's reason codes. The sentence "
        "uses the user's own value (\"Last listened 21 days ago\").\n\n"
        "Reason families: Auto-renew off · Recently cancelled · Payment method · Plan timing · Thin payment "
        "history · New subscriber · Price · Listening dropped · Listening quality · Profile.\n\n"
        "Caveat: SHAP explains the *model*, not the customer's real motive. \"Payment method 38\" is a "
        "pattern in the data (the methods are anonymised), not a known cause.\n\n"
        "Example sentences below use made-up values.\n\n" + "\n".join(rows) + "\n")


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "docs" / "reason_codes.md"
    write_doc(out)
    print(f"wrote {out}")
