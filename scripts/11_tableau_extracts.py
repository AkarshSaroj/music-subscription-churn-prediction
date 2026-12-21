"""Step 11: tidy CSV extracts for the Tableau Public dashboards (outputs/tableau/*.csv).

Tableau Public reads text files, not DuckDB or Parquet, so this turns the outputs of steps 4–9 into small
CSVs with Title Case column names and ISO dates. Nothing is re-modelled. No user-level rows are exported.

    .venv/bin/python scripts/11_tableau_extracts.py

  kpis.csv               headline numbers shown as big-number tiles (Metric, Value, Display)
  monthly_kpis.csv       paying subscribers, revenue, ARPPU, monthly churn and the North Star (MAPL) by month
  cohort_retention.csv   share of each first-payment cohort still paying N months later
  churn_by_segment.csv   March 2017 churn rate and lift by segment
  survival_by_group.csv  Kaplan-Meier retention at 3 and 12 months by group (step 5)
  risk_deciles.csv       predicted vs actual churn by risk decile, March 2017 (long format)
  model_scorecard.csv    model vs baselines on March 2017
  drivers.csv            top SHAP drivers
  personas.csv           risk personas with offer, churners and expected loss
  retention_plans.csv    plan comparison at effect 5/15/25%, revenue and margin basis
  targeting_mix.csv      who the EV plan targets, by persona and offer
  review_themes.csv      main complaint themes in 1–2 star Play Store reviews, by app (step 8)
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT, SQL = ROOT / "outputs", ROOT / "outputs" / "sql_results"
DEST = OUT / "tableau"
OFFER = {"A": "A: 30% off next month", "B": "B: free month", "C": "C: nudge"}


def lakh(v):
    return f"Rs {v / 1e5:,.1f} lakh"


def crore(v):
    return f"Rs {v / 1e7:,.2f} crore"


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    out = {}

    bh = pd.read_csv(SQL / "01_business_health.csv", parse_dates=["month"])
    mc = pd.read_csv(SQL / "02_monthly_churn.csv", parse_dates=["month"])
    ns = pd.read_csv(SQL / "06_north_star.csv", parse_dates=["month"])
    m = bh.merge(mc[["month", "churn_rate", "full_30_day_window"]], on="month", how="left") \
          .merge(ns[["month", "mapl_10_days", "mapl_share_of_payers", "partial_month"]], on="month", how="left")
    m = m[(m.month >= "2015-02-01") & (m.month <= "2017-02-01")]          # drop the partial first month and Mar 2017
    m["churn_rate"] = m.churn_rate.where(m.full_30_day_window.fillna(False))
    out["monthly_kpis.csv"] = pd.DataFrame({
        "Date": m.month.dt.strftime("%Y-%m-%d"), "Paying Subscribers": m.paying_subscribers,
        "Revenue Rs Crore": (m.revenue_inr / 1e7).round(3), "ARPPU Rs": m.arppu_inr,
        "Monthly Churn Rate": m.churn_rate, "MAPL": m.mapl_10_days, "MAPL Share Of Payers": m.mapl_share_of_payers})

    co = pd.read_csv(SQL / "03_cohort_retention.csv", parse_dates=["cohort"])
    co = co[(~co.left_censored) & (co.months_since <= 24) & (co.cohort <= "2016-12-01")]
    out["cohort_retention.csv"] = pd.DataFrame({
        "Cohort": co.cohort.dt.strftime("%Y-%m"), "Months Since Start": co.months_since,
        "Cohort Users": co.cohort_users, "Retention": co.retention})

    seg = pd.read_csv(SQL / "04_churn_by_segment.csv")
    seg = seg[seg.split == "test"]
    out["churn_by_segment.csv"] = pd.DataFrame({
        "Segment Type": seg.segment_type.str.replace("_", " ").str.capitalize(), "Segment": seg.segment.astype(str),
        "Users": seg.users, "Churn Rate": seg.churn_rate, "Lift": seg.lift, "Revenue At Risk Rs": seg.revenue_at_risk_inr})

    sv = pd.read_csv(OUT / "survival_retention_by_group.csv")
    out["survival_by_group.csv"] = pd.DataFrame({
        "Grouping": sv.grouping, "Group": sv.group.astype(str), "Users": sv.users,
        "Retention 3 Months": sv.ret_3m.round(4), "Retention 12 Months": sv.ret_12m.round(4),
        "Median Months": sv.median_months.round(1)})

    scored = pd.read_parquet(ROOT / "data" / "processed" / "scored_users_2017_03.parquet")
    d = scored.groupby("risk_decile").agg(users=("msno", "size"), pred=("prob", "mean"), act=("is_churn", "mean"),
                                          churners=("is_churn", "sum"), loss=("expected_loss_inr", "sum")).reset_index()
    out["risk_deciles.csv"] = pd.concat([
        pd.DataFrame({"Risk Decile": d.risk_decile, "Series": "Actual", "Churn Rate": d.act.round(4),
                      "Users": d.users, "Churners": d.churners, "Expected Loss Rs": d.loss.round(0)}),
        pd.DataFrame({"Risk Decile": d.risk_decile, "Series": "Predicted", "Churn Rate": d.pred.round(4),
                      "Users": d.users, "Churners": d.churners, "Expected Loss Rs": d.loss.round(0)})])

    mm = pd.read_csv(OUT / "model_metrics.csv")
    mm = mm[mm.model != "LightGBM + isotonic (Feb val)"]
    short = {"rule (a) auto-renew off": "Rule: auto-renew off", "rule (b) auto-renew off OR cancel": "Rule: off OR cancelled",
             "logistic regression": "Logistic regression", "LightGBM": "LightGBM (AI)"}
    out["model_scorecard.csv"] = pd.DataFrame({
        "Model": mm.model.map(short), "ROC AUC": mm.roc_auc.round(3), "PR AUC": mm.pr_auc.round(3),
        "Top 10 Pct Capture": mm.capture_top10.round(4), "Lift At 10 Pct": mm.lift_top10.round(2),
        "Is AI": (mm.model == "LightGBM").astype(int)})

    g = pd.read_csv(OUT / "shap_global_importance.csv").head(12)
    out["drivers.csv"] = pd.DataFrame({"Driver": g.label, "Family": g.family, "Mean Abs SHAP": g.mean_abs_shap.round(4)})

    ps = pd.read_csv(OUT / "personas.csv")
    sys_path = str(ROOT / "scripts")
    import sys
    sys.path.insert(0, sys_path)
    from retention import PERSONA_OFFER
    out["personas.csv"] = pd.DataFrame({
        "Persona": ps.persona, "Users": ps.users, "Avg Probability": ps.avg_prob.round(4), "Churn Rate": ps.churn_rate.round(4),
        "Churners": ps.churners, "Share Of All Churners": ps.share_of_all_churners.round(4),
        "Revenue At Risk Rs Lakh": (ps.revenue_at_risk_inr / 1e5).round(2), "Expected Loss Rs Lakh": (ps.expected_loss_inr / 1e5).round(2),
        "Main Reason": ps.top_reason, "Offer": ps.persona.map(PERSONA_OFFER).map(OFFER)})

    pc = pd.read_csv(OUT / "retention_plan_comparison.csv")
    pshort = {"EV-targeted persona plan": "EV-targeted persona plan", "EV-targeted best offer per user": "EV best offer per user",
              "Blanket 30% off to all expiring users": "Blanket 30% off: everyone",
              "Blanket 30% off, random users, same budget": "Blanket 30% off: same budget"}
    out["retention_plans.csv"] = pd.DataFrame({
        "Plan": pc.plan.map(pshort), "Basis": pc.basis.str.capitalize(), "Offer Effect": (pc.effect * 100).round().astype(int).astype(str) + "%",
        "Users": pc.users, "Cost Rs Lakh": (pc.cost_inr / 1e5).round(2), "Saves": pc.saves_on_actual_churners.round(0),
        "Net Rs Lakh": (pc.net_inr / 1e5).round(2), "ROI": pc.roi.round(2),
        "Is Targeted": pc.plan.str.startswith("EV").astype(int)})

    mix = pd.read_csv(OUT / "retention_targeting_mix.csv")
    out["targeting_mix.csv"] = pd.DataFrame({
        "Persona": mix.persona, "Offer": mix.offer.map(OFFER), "Users": mix.users, "Cost Rs": mix.cost_inr.round(0),
        "Expected Saves": mix.expected_saves.round(0), "Actual Churn Rate": mix.actual_churn.round(4)})

    th = OUT / "review_themes_by_app.csv"
    if th.exists():
        t = pd.read_csv(th, index_col=0)
        t = t.drop(columns=["all apps"], errors="ignore").reset_index().melt(id_vars=t.index.name or "index", var_name="App", value_name="Share")
        t.columns = ["Theme", "App", "Share"]
        out["review_themes.csv"] = t.assign(Share=t.Share.round(4))

    # headline tiles
    ov = json.load(open(ROOT / "app" / "data" / "overview.json")) if (ROOT / "app" / "data" / "overview.json").exists() else {}
    ret = json.load(open(OUT / "retention_summary.json"))
    feb = m[m.month == "2017-02-01"].iloc[0]
    lg = mm[mm.model == "LightGBM"].iloc[0]
    base_plan = pc[(pc.plan == "EV-targeted persona plan") & (pc.basis == "revenue") & (pc.effect == 0.15)].iloc[0]
    blanket = pc[(pc.plan == "Blanket 30% off to all expiring users") & (pc.basis == "revenue") & (pc.effect == 0.15)].iloc[0]
    kp = [
        ("Paying subscribers", feb.paying_subscribers, f"{feb.paying_subscribers / 1e6:.2f}M", "Paying subscribers, Feb 2017 (1.00M in Jan 2016)"),
        ("Monthly revenue", feb.revenue_inr, crore(feb.revenue_inr), "Revenue in Feb 2017 (ARPPU Rs 124, down from Rs 148)"),
        ("Churn March", scored.is_churn.mean(), f"{scored.is_churn.mean():.1%}", "Churn among 970,960 plans expiring in Mar 2017 (Feb: 6.4%)"),
        ("MAPL share", feb.mapl_share_of_payers, f"{feb.mapl_share_of_payers:.0%}", "North Star: payers active 10+ days in Feb 2017"),
        ("ROC AUC", lg.roc_auc, f"{lg.roc_auc:.3f}", "Model ROC-AUC on March (out of time)"),
        ("Top decile capture", lg.capture_top10, f"{lg.capture_top10:.1%}", "Churners caught in the riskiest 10% (rule: 46%)"),
        ("Revenue at risk", ov.get("revenue_at_risk_inr", 0), lakh(ov.get("revenue_at_risk_inr", 0)), "Monthly revenue of March churners"),
        ("Calibration gap", 1.6, "1.6 pts", "Worst decile gap after recalibration (target 2 pts)"),
        ("Targeted users", ret["targeted_users"], f"{ret['targeted_users']:,}", "Users targeted within the Rs 5 lakh budget"),
        ("Plan net", base_plan.net_inr, lakh(base_plan.net_inr), f"Net value, one month (blanket 30% off loses Rs {-blanket.net_inr/1e7:.2f} crore)"),
        ("Plan ROI", base_plan.roi, f"{base_plan.roi:.1f}x", "Return on offer spend (3.3x on margin basis)"),
        ("AB sample", ret["power"][1]["total"], f"{ret['power'][1]['total']:,}", "A/B users needed (80/20, 10% relative drop)"),
    ]
    out["kpis.csv"] = pd.DataFrame(kp, columns=["Metric", "Value", "Display", "Caption"])

    for name, df in out.items():
        df.to_csv(DEST / name, index=False)
        print(f"{name:24s} {len(df):5,} rows  {', '.join(df.columns)}")


if __name__ == "__main__":
    main()
