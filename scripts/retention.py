"""Persona -> offer playbook and per-user expected value (same rules as notebooks/09_retention_strategy.ipynb).

Used by the Streamlit copilot (app/) and scripts/10_build_app_data.py.
"""
from __future__ import annotations

from _common import load_config

PERSONA_OFFER = {
    "Manual renewers (auto-renew off)": "A",
    "Manual renewers, irregular expiry dates": "B",
    "Recent cancellers": "B",
    "Auto-renewers on risky payment/price": "C",
    "1-year-mark auto-renewers, barely listening": "C",
    "Lower risk (not in top 30%)": "C",
}
OFFER_EFFECT_MULT = {"A": 0.8, "B": 1.0, "C": 1 / 3}
OFFER_NAME = {"A": "30% off next month for switching auto-renew on",
              "B": "One free month (win-back)",
              "C": "Low-cost nudge (reminder / playlist / payment check)"}
PERSONA_ANGLE = {
    "Manual renewers (auto-renew off)": "Their plan ends unless they pay by hand. Make switching on auto-renew worth it.",
    "Manual renewers, irregular expiry dates": "Almost certain to leave and on an unusual plan cycle. Only a strong win-back offer has a chance.",
    "Recent cancellers": "They already pressed cancel. Offer a reason to stay and ask what went wrong.",
    "Auto-renewers on risky payment/price": "Auto-renew is on, but their payment method is linked to failed renewals. Ask them to check their payment details.",
    "1-year-mark auto-renewers, barely listening": "At their one-year anniversary and barely listening. Re-engage them with music, not money.",
    "Lower risk (not in top 30%)": "Low risk. No offer needed; at most a light engagement nudge.",
}


def offer_cost():
    o = load_config()["offers"]
    return {"A": o["A_30pct_off_next_month"], "B": o["B_free_month"], "C": o["C_nudge"]}


def expected_value(p: float, offer: str, effect: float | None = None, value: float | None = None) -> dict:
    cfg = load_config()
    effect = cfg["offer_effect"]["base"] if effect is None else effect
    value = cfg["economics"]["saved_sub_value_inr"] if value is None else value
    e = effect * OFFER_EFFECT_MULT[offer]
    saved = p * e
    cost = offer_cost()[offer] if offer == "C" else offer_cost()[offer] * (1 - p + saved)
    return {"offer": offer, "offer_name": OFFER_NAME[offer], "p_saved": saved, "expected_cost_inr": cost,
            "ev_inr": saved * value - cost}
