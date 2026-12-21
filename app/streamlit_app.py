"""Tarang Music retention copilot (Streamlit).

    .venv/bin/python scripts/10_build_app_data.py      # once, builds app/data/
    .venv/bin/streamlit run app/streamlit_app.py

Pages: Overview (KPIs, risk deciles, personas, plan) and Subscriber lookup (risk, reasons,
AI explanation, offer and message draft). "Tarang Music" is fictional; the data is the real KKBox
dataset (Taiwan, 2015–2017), with amounts in Rs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP.parent / "scripts"))
from copilot import explain  # noqa: E402
from retention import PERSONA_ANGLE  # noqa: E402

BLUE, ORANGE, GREY, INK2 = "#257de0", "#f47230", "#9c9c9c", "#666666"
st.set_page_config(page_title="Tarang Music · Retention copilot", page_icon="🎵", layout="wide")


@st.cache_data
def load():
    users = pd.read_parquet(APP / "data" / "users.parquet")
    users["persona_angle"] = users.persona.map(PERSONA_ANGLE)
    overview = json.load(open(APP / "data" / "overview.json"))
    return users, overview


def rs(v, unit="auto"):
    if unit == "lakh" or (unit == "auto" and abs(v) >= 1e5):
        return f"Rs {v / 1e5:,.1f} lakh"
    return f"Rs {v:,.0f}"


if not (APP / "data" / "users.parquet").exists():
    st.error("App data not found. Run `.venv/bin/python scripts/10_build_app_data.py` first.")
    st.stop()
users, ov = load()

st.sidebar.title("🎵 Tarang Music")
st.sidebar.caption("Retention copilot · March 2017 renewals")
PAGES = ["Overview", "Subscriber lookup", "About"]
_q = st.query_params.get("page", "overview").lower()   # deep link, e.g. ?page=lookup
_default = {"overview": 0, "lookup": 1, "about": 2}.get(_q, 0)
page = st.sidebar.radio("Page", PAGES, index=_default, label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption("Fictional app on the real KKBox churn dataset (Taiwan, 2015–17). Amounts converted to Rs. "
                   "Model: LightGBM, trained on Feb 2017, tested on Mar 2017.")

if page == "Overview":
    st.title("Who is about to leave, and what to do about it")
    c = st.columns(5)
    c[0].metric("Plans expiring", f"{ov['users']:,}")
    c[1].metric("Churn rate (actual)", f"{ov['churn_rate']:.1%}", help=f"Predicted after recalibration: {ov['predicted_churn']:.1%}")
    c[2].metric("Revenue at risk / month", rs(ov["revenue_at_risk_inr"]))
    c[3].metric("Churners in top-10% risk", f"{ov['top10_capture']:.0%}")
    c[4].metric(f"Users targeted ({rs(ov['retention']['cost_inr'])})", f"{ov['retention']['targeted_users']:,}")

    left, right = st.columns([1, 1.5])
    with left:
        st.subheader("Churn by risk decile")
        d = pd.DataFrame(ov["deciles"])
        fig = go.Figure()
        fig.add_bar(x=d.risk_decile, y=d.churn_rate, name="actual", marker_color=GREY)
        fig.add_bar(x=d.risk_decile, y=d.avg_prob, name="predicted", marker_color=BLUE)
        fig.update_layout(barmode="group", height=330, margin=dict(l=10, r=10, t=10, b=10), yaxis_tickformat=".0%",
                          xaxis_title="risk decile (1 = highest)", legend=dict(orientation="h", y=1.1), plot_bgcolor="white")
        fig.update_yaxes(gridcolor="#e6e6e6")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        st.subheader("Risk personas (top 30% by risk)")
        p = pd.DataFrame(ov["personas"])
        p = p[["persona", "users", "churn_rate", "expected_loss_inr", "top_reason"]].round({"expected_loss_inr": 0, "churn_rate": 3})
        st.dataframe(p, hide_index=True, use_container_width=True, column_config={
            "persona": "Persona", "users": st.column_config.NumberColumn("Users", format="localized"),
            "churn_rate": st.column_config.ProgressColumn("Churn rate", format="percent", min_value=0, max_value=1),
            "expected_loss_inr": st.column_config.NumberColumn("Exp. loss / month (Rs)", format="localized"),
            "top_reason": "Main reason"})
    st.subheader("Retention plan vs blanket discount (one month, revenue basis, 15% effect)")
    plans = pd.DataFrame(ov["retention"]["plans"])[["plan", "users", "cost_inr", "saves_on_actual_churners", "net_inr", "roi"]].round({"cost_inr": 0, "saves_on_actual_churners": 0, "net_inr": 0})
    st.dataframe(plans, hide_index=True, use_container_width=True, column_config={
        "plan": "Plan", "users": st.column_config.NumberColumn("Users", format="localized"),
        "cost_inr": st.column_config.NumberColumn("Cost (Rs)", format="localized"),
        "saves_on_actual_churners": st.column_config.NumberColumn("Saves (backtest)", format="localized"),
        "net_inr": st.column_config.NumberColumn("Net (Rs)", format="localized"),
        "roi": st.column_config.NumberColumn("ROI", format="%.1fx")})

elif page == "Subscriber lookup":
    st.title("Subscriber lookup")
    pick = st.columns([2, 2, 1])
    persona = pick[0].selectbox("Persona", ["All"] + sorted(users.persona.unique()))
    pool = users if persona == "All" else users[users.persona == persona]
    pool = pool.sort_values("prob", ascending=False)
    search = pick[1].text_input("…or search a user ID (msno, first characters)")
    if search:
        pool = users[users.msno.str.startswith(search.strip())]
        if pool.empty:
            st.warning("No user with that ID in the app sample (highest-risk 15,000 + 10,000 random).")
            st.stop()
    options = pool.head(300)
    label = {m: f"{m[:12]}…  ·  {'>99%' if p > 0.99 else f'{p:.0%}'} risk  ·  {per}" for m, p, per in zip(options.msno, options.prob, options.persona)}
    msno = st.selectbox("Subscriber (highest risk first)", options.msno, format_func=label.get)
    lang = pick[2].radio("Message language", ["English", "Hinglish"])
    u = users[users.msno == msno].iloc[0].to_dict()

    k = st.columns(5)
    k[0].metric("Churn probability", ">99%" if u["prob"] > 0.99 else f"{u['prob']:.0%}")
    k[1].metric("Risk decile", f"{u['risk_decile']} of 10")
    k[2].metric("Monthly price", rs(u["price_inr_month"] or 0))
    k[3].metric("Offer", u["offer"], help=u["offer_name"])
    k[4].metric("Expected value of offer", rs(u["ev_inr"]))
    st.markdown(f"**Persona:** {u['persona']}. {u['persona_angle']}")

    left, right = st.columns([1, 1.1])
    with left:
        st.subheader("Why the model flags them")
        for i in (1, 2, 3):
            if u.get(f"reason{i}"):
                st.markdown(f"{i}. **{u[f'reason{i}_family']}**: {u[f'reason{i}']}")
        sh = pd.DataFrame(json.loads(u["top_shap_json"])).iloc[::-1]
        sh["text"] = sh.label + " = " + sh.value.fillna("missing").astype(str).str.slice(0, 12)
        fig = go.Figure(go.Bar(x=sh.shap, y=sh.text, orientation="h",
                               marker_color=[ORANGE if v > 0 else BLUE for v in sh.shap]))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white",
                          title=dict(text="Top 8 SHAP contributions (log-odds; orange raises risk)", font=dict(size=13)))
        fig.update_xaxes(gridcolor="#e6e6e6", zerolinecolor=INK2)
        st.plotly_chart(fig, use_container_width=True)
        facts = {"Auto-renew on last payment": "on" if u["last_auto_renew"] == 1 else "off",
                 "Last action was a cancellation": "yes" if u["last_is_cancel"] == 1 else "no",
                 "Plan length (days)": u["last_plan_days"], "Payment method": u["last_payment_method"],
                 "Days to plan expiry": u["days_to_last_expiry"], "Tenure (days since first payment)": u["tenure_days"],
                 "Active days last month": u["active_days_1m"], "Days since last listened": u["days_since_last_active"]}
        st.dataframe(pd.DataFrame(facts.items(), columns=["Fact", "Value"]).astype(str), hide_index=True, use_container_width=True)
    with right:
        st.subheader("AI copilot")
        use_llm = st.toggle("Use Gemini (falls back to templates without a key)", value=True)
        with st.spinner("Writing explanation…"):
            ans = explain(u, lang, use_llm)
        st.markdown(f"**For the PM:** {ans['pm_summary']}")
        st.markdown(f"**Recommended offer:** {u['offer_name']}. {ans['why_offer']}")
        st.markdown("**Draft message to the subscriber:**")
        st.info(f"**{ans['message_subject']}**\n\n{ans['message_body']}")
        st.caption(f"Source: {ans['source']}. Check before sending; the draft never includes personal data.")

else:
    st.title("About this copilot")
    st.markdown("""
- **Data:** KKBox's churn dataset (WSDM 2018; Taiwan, 2015–17), presented as the fictional Indian app *Tarang Music*.
  Amounts are NT$ × 0.8 = Rs. User IDs are KKBox's anonymised hashes.
- **Model:** LightGBM on 55 payment, listening and profile features. Trained on Feb 2017 renewals and tested
  out-of-time on Mar 2017 (ROC-AUC 0.870, top-10% capture 60.5%). Probabilities are recalibrated to the month's
  churn rate (prior shift).
- **Reasons:** each user's top SHAP contributions, mapped to plain English (`scripts/reason_codes.py`).
- **Personas:** K-means on SHAP profiles of the top 30% by risk (5 personas).
- **Offers:** persona playbook + expected value = p × effect × saved-sub value (Rs 2,007) − expected offer cost.
- **AI text:** Gemini writes the PM summary and message draft from these facts only. Answers are cached, and
  templates are used when no key is set.
- **Sample:** the app holds the 15,000 highest-risk users plus 10,000 random users from the explained set.
""")
