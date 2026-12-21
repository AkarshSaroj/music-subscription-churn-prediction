"""Build the small data files the Streamlit copilot reads (app/data/, git-ignored).

    .venv/bin/python scripts/10_build_app_data.py

Needs steps 6, 7 and 9 to have run. Writes:
  app/data/users.parquet      ~25,000 March 2017 users: the 15,000 highest-risk, plus 10,000 random
                              users from the explained set. Holds score, persona, top 3 reasons,
                              top 8 SHAP features with values, key facts, offer and EV.
  app/data/overview.json      KPIs, persona table, decile table, targeting summary.
User IDs (msno) are KKBox's anonymised hashes.
"""
import json

import numpy as np
import pandas as pd

from _common import PROCESSED, ROOT
import reason_codes as rc
from retention import PERSONA_OFFER, expected_value

APP_DATA = ROOT / "app" / "data"
FACTS = ["last_auto_renew", "last_is_cancel", "last_plan_days", "last_paid_inr", "last_payment_method",
         "days_to_last_expiry", "tenure_days", "active_days_1m", "hours_1m", "days_since_last_active",
         "tx_count_12m", "city", "age", "gender"]


def main():
    APP_DATA.mkdir(parents=True, exist_ok=True)
    ex = pd.read_parquet(PROCESSED / "user_explanations_2017_03.parquet")
    scored = pd.read_parquet(PROCESSED / "scored_users_2017_03.parquet")
    shap = pd.read_parquet(PROCESSED / "shap_values_2017_03.parquet")
    feats = pd.read_parquet(PROCESSED / "features_2017_03.parquet", columns=["msno"] + FACTS)

    top = ex.nlargest(15_000, "prob")
    rest = ex.drop(top.index).sample(10_000, random_state=42)
    users = pd.concat([top, rest]).drop_duplicates("msno")
    sh = shap.set_index("msno").loc[users.msno]
    F = [c for c in sh.columns]
    vals = feats.set_index("msno").loc[users.msno]

    top_feats = []
    full = pd.read_parquet(PROCESSED / "features_2017_03.parquet").set_index("msno").loc[users.msno, F]
    for i in range(len(sh)):
        row = sh.iloc[i].values
        idx = np.argsort(-np.abs(row))[:8]
        top_feats.append(json.dumps([{"feature": F[j], "label": rc.label(F[j]), "shap": round(float(row[j]), 4),
                                      "value": None if pd.isna(full.iloc[i, j]) else str(full.iloc[i, j])} for j in idx]))
    users = users.reset_index(drop=True)
    users["top_shap_json"] = top_feats
    users = users.join(vals.reset_index(drop=True))
    users["offer"] = users.persona.map(PERSONA_OFFER)
    ev = [expected_value(p, o) for p, o in zip(users.prob, users.offer)]
    users["offer_name"] = [e["offer_name"] for e in ev]
    users["ev_inr"] = [e["ev_inr"] for e in ev]
    users["expected_offer_cost_inr"] = [e["expected_cost_inr"] for e in ev]
    for c in ["last_payment_method", "city", "gender"]:
        users[c] = users[c].astype("string")
    users.drop(columns=["random100k", "score_raw"]).to_parquet(APP_DATA / "users.parquet", index=False)

    personas = pd.read_csv(ROOT / "outputs" / "personas.csv")
    dec = scored.groupby("risk_decile").agg(users=("msno", "size"), avg_prob=("prob", "mean"), churn_rate=("is_churn", "mean"),
                                            expected_loss_inr=("expected_loss_inr", "sum")).reset_index()
    retention = json.load(open(ROOT / "outputs" / "retention_summary.json"))
    overview = {
        "month": "March 2017", "users": int(len(scored)), "churn_rate": float(scored.is_churn.mean()),
        "predicted_churn": float(scored.prob.mean()), "churners": int(scored.is_churn.sum()),
        "revenue_at_risk_inr": float((scored.price_inr_month.fillna(0) * scored.is_churn).sum()),
        "expected_loss_inr": float(scored.expected_loss_inr.sum()),
        "top10_capture": float(scored.nsmallest(int(0.1 * len(scored)), "risk_decile").is_churn.sum() / scored.is_churn.sum()),
        "personas": personas.to_dict("records"), "deciles": dec.to_dict("records"),
        "retention": {"targeted_users": retention["targeted_users"], "cost_inr": retention["targeted_cost_inr"],
                      "plans": retention["comparison_base_revenue"]},
    }
    json.dump(overview, open(APP_DATA / "overview.json", "w"), indent=1, default=float)
    size = (APP_DATA / "users.parquet").stat().st_size / 1e6
    print(f"app/data/users.parquet: {len(users):,} users, {size:.1f} MB; overview.json written")


if __name__ == "__main__":
    main()
