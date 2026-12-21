"""Step 12: build the leadership deck (docs/Tarang_Music_churn_deck.pptx) with python-pptx.

Every number comes from the project's own outputs (outputs/*.md, *.csv, *.json, outputs/tableau/*.csv).
Charts are native PowerPoint charts built from those CSVs, or figures from outputs/figures/.
    .venv/bin/python scripts/12_build_deck.py
"""
import json
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUTD = ROOT / "outputs"
FIG = OUTD / "figures"
TAB = OUTD / "tableau"
OUT = ROOT / "docs" / "Tarang_Music_churn_deck.pptx"
REPO_URL = "https://github.com/AkarshSaroj/music-subscription-churn-prediction"

BLUE, ORANGE, AQUA = RGBColor(0x25, 0x7D, 0xE0), RGBColor(0xF4, 0x72, 0x30), RGBColor(0x00, 0xB8, 0x94)
GREY, LGREY, PALE = RGBColor(0x9C, 0x9C, 0x9C), RGBColor(0xC8, 0xC8, 0xC8), RGBColor(0xF2, 0xF5, 0xFA)
INK, INK2, WHITE = RGBColor(0x19, 0x19, 0x19), RGBColor(0x59, 0x59, 0x59), RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Arial"
W, H = Inches(13.333), Inches(7.5)
MARGIN = Inches(0.6)

prs = Presentation()
prs.slide_width, prs.slide_height = W, H
BLANK = prs.slide_layouts[6]
TEXTBOXES = []


def text(slide, x, y, w, h, paras, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         fill=None):
    """paras: str or list of str / (str, dict) with optional keys size, color, bold, bullet, space."""
    box = slide.shapes.add_textbox(x, y, w, h)
    if fill is not None:
        box.fill.solid(); box.fill.fore_color.rgb = fill
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.05)
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        t, o = (p, {}) if isinstance(p, str) else p
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.space_after = Pt(o.get("space", 6))
        run = para.add_run()
        run.text = ("•  " + t) if o.get("bullet") else t
        f = run.font
        f.name, f.size, f.bold = FONT, Pt(o.get("size", size)), o.get("bold", bold)
        f.color.rgb = o.get("color", color)
        TEXTBOXES.append((len(prs.slides), run.text, o.get("size", size)))
    return box


def new_slide(title, kicker=None, notes=""):
    s = prs.slides.add_slide(BLANK)
    if kicker:
        text(s, MARGIN, Inches(0.3), W - 2 * MARGIN, Inches(0.4), kicker.upper(), size=14, color=BLUE, bold=True)
    text(s, MARGIN, Inches(0.6), W - 2 * MARGIN, Inches(1.0), title, size=24, bold=True)
    line = s.shapes.add_connector(1, MARGIN, Inches(1.58), W - MARGIN, Inches(1.58))
    line.line.color.rgb = BLUE; line.line.width = Pt(1.5)
    text(s, W - Inches(1.2), H - Inches(0.55), Inches(0.8), Inches(0.45), str(len(prs.slides)), size=14,
         color=INK2, align=PP_ALIGN.RIGHT)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def source(slide, txt):
    text(slide, MARGIN, H - Inches(0.6), W - Inches(2.2), Inches(0.45), "Source: " + txt, size=14, color=INK2)


def picture(slide, path, x, y, w=None, h=None):
    return slide.shapes.add_picture(str(path), x, y, width=w, height=h)


def kpi(slide, x, y, w, value, label, color=BLUE):
    text(slide, x, y, w, Inches(0.85), value, size=40, bold=True, color=color, align=PP_ALIGN.CENTER)
    text(slide, x, y + Inches(0.85), w, Inches(1.0), label, size=14, color=INK2, align=PP_ALIGN.CENTER)


def bar_chart(slide, x, y, w, h, cats, vals, colors, fmt, gap=60, vmin=0):
    cd = CategoryChartData()
    cd.categories = cats
    cd.add_series("v", vals)
    ch = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, x, y, w, h, cd).chart
    ch.font.name, ch.font.size, ch.font.color.rgb = FONT, Pt(14), INK2
    ch.has_legend = False
    ch.has_title = False
    plot = ch.plots[0]
    plot.gap_width = gap
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = fmt, False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.name, dl.font.color.rgb = Pt(14), FONT, INK
    ser = plot.series[0]
    ser.invert_if_negative = False
    for i, c in enumerate(colors):
        pt = ser.points[i]
        pt.format.fill.solid(); pt.format.fill.fore_color.rgb = c
    va = ch.value_axis
    va.visible = False
    va.has_major_gridlines = False
    va.maximum_scale = max(vals) * 1.3
    va.minimum_scale = vmin
    ca = ch.category_axis
    ca.format.line.color.rgb = LGREY
    ca.tick_labels.font.size = Pt(14)
    ca.reverse_order = True
    return ch


def box(slide, x, y, w, h, title, body, color=BLUE):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shp.fill.solid(); shp.fill.fore_color.rgb = PALE
    shp.line.color.rgb = color; shp.line.width = Pt(1.25)
    shp.adjustments[0] = 0.08
    text(slide, x + Inches(0.05), y + Inches(0.05), w - Inches(0.1), Inches(0.45), title, size=16, bold=True, color=color)
    text(slide, x + Inches(0.05), y + Inches(0.5), w - Inches(0.1), h - Inches(0.55), body, size=14, color=INK)


def lakh(x):
    return f"Rs {x / 1e5:,.1f} lakh"


# ------------------------------------------------------------------ data
ms = pd.read_csv(TAB / "model_scorecard.csv")
pe = pd.read_csv(TAB / "personas.csv")
rp = pd.read_csv(TAB / "retention_plans.csv")
rs = json.loads((OUTD / "retention_summary.json").read_text())
ab = pd.read_csv(OUTD / "ab_simulated_readout.csv").set_index("metric").value
rv = json.loads((OUTD / "review_summary.json").read_text())

plan = next(p for p in rs["comparison_base_revenue"] if p["plan"] == "EV-targeted persona plan")
blanket = next(p for p in rs["comparison_base_revenue"] if p["plan"].startswith("Blanket 30% off to all"))
assert round(plan["net_inr"] / 1e5, 1) == 67.3 and round(plan["roi"], 1) == 13.5
power8020 = next(p for p in rs["power"] if p["split"].startswith("80/20"))
manual = pe[pe.Persona.str.startswith("Manual renewers (auto")].iloc[0]

# ------------------------------------------------------------------ 1 title
s = prs.slides.add_slide(BLANK)
band = s.shapes.add_shape(1, 0, 0, W, H); band.fill.solid(); band.fill.fore_color.rgb = BLUE; band.line.fill.background()
text(s, Inches(0.9), Inches(1.9), Inches(11.5), Inches(1.6),
     "Predicting and preventing subscriber churn at Tarang Music", size=40, bold=True, color=WHITE)
text(s, Inches(0.9), Inches(3.6), Inches(11.5), Inches(1.0),
     "Rs 5 lakh of targeted offers could protect about Rs 67 lakh of revenue a month", size=24, color=WHITE)
text(s, Inches(0.9), Inches(5.0), Inches(11.5), Inches(1.6),
     ["Akarsh Saroj  ·  Product / business analyst portfolio project",
      "Tarang Music is fictional; the data is the real KKBox churn dataset (Taiwan, 2015-17), amounts shown in Rs",
      "Code: github.com/AkarshSaroj/music-subscription-churn-prediction"], size=16, color=WHITE)
s.notes_slide.notes_text_frame.text = (
    "Framing first: Tarang Music is a made-up Indian music app. The numbers come from the real KKBox dataset from "
    "Taiwan (2015-17), with NT$ converted to Rs at 0.8. The review analysis uses real 2018-26 Play Store reviews of "
    "Indian music apps. The ask on the last slide is an A/B test, not a full rollout.")

# ------------------------------------------------------------------ 2 exec summary
s = new_slide("A churn model plus expected-value targeting turns Rs 5 lakh of offers into about Rs 67 lakh a month",
              "Executive summary",
              notes="Four numbers. Rs 95.8 lakh is the monthly revenue of March 2017 churners. The model finds 60.5% of churners "
                    "in the riskiest 10% of users. The plan spends Rs 5 lakh where the expected value is highest and is "
                    "backtested on March at a 15% offer effect. That effect is an assumption, which is why the ask is an A/B test.")
cw = (W - 2 * MARGIN) / 4
for i, (v, l, c) in enumerate([
        ("Rs 95.8L", "monthly revenue lost to churn in March 2017 (9.0% of 970,960 expiring plans)", INK),
        ("60.5%", "of churners found in the riskiest 10% of users (ROC-AUC 0.870)", BLUE),
        (f"Rs {plan['net_inr'] / 1e5:.1f}L", f"net value of the targeted plan in one month, from a Rs 5 lakh budget", BLUE),
        (f"{plan['roi']:.1f}x", "return on offer spend (3.3x on a 30% margin basis)", BLUE)]):
    kpi(s, MARGIN + i * cw, Inches(1.9), cw, v, l, c)
text(s, MARGIN, Inches(4.0), W - 2 * MARGIN, Inches(2.8), [
    ("Churn is a payment problem first: auto-renew off churns at 41% vs 4.5%, and a cancellation means a 64% churn rate.", {"bullet": True}),
    ("A LightGBM model with SHAP reason codes ranks every expiring user and explains why, in 5 personas a CRM team can act on.", {"bullet": True}),
    ("Matching each persona to an offer by expected value beats a blanket 30% discount, which would lose Rs 1.14 crore.", {"bullet": True}),
    ("Recommendation: run an 80/20 A/B test on 16,978 targeted users (about 5-6 weeks to read out) before scaling.", {"bullet": True, "bold": True})],
    size=17)
source(s, "March 2017 out-of-time test; outputs/model_results.md, retention_strategy.md")

# ------------------------------------------------------------------ 3 problem
s = new_slide("Payers grew 22% in 13 months, but revenue per user fell 16% and churn jumped to 9% in March 2017",
              "The problem",
              notes="Growth is coming from more users at lower prices. Churn in the label files went from 6.4% in February to 9.0% "
                    "in March. Rs 95.8 lakh a month is the revenue of March churners, about Rs 11.5 crore a year.")
kpi(s, MARGIN, Inches(1.9), Inches(3.0), "1.22M", "paying subscribers in Feb 2017 (1.00M in Jan 2016)", BLUE)
kpi(s, MARGIN, Inches(3.65), Inches(3.0), "Rs 124", "revenue per paying user, down from Rs 148", INK)
kpi(s, MARGIN, Inches(5.4), Inches(3.0), "9.0%", "churn in Mar 2017, up from 6.4% in Feb", ORANGE)
picture(s, FIG / "04_business_health.png", Inches(3.9), Inches(1.9), w=Inches(8.8))
text(s, Inches(3.9), Inches(4.2), Inches(8.8), Inches(2.4), [
    ("12% of expiring users had auto-renew off; they hold 57% of March revenue at risk.", {"bullet": True}),
    ("New subscribers are fragile: 11.7% leave at the first renewal; median tenure is 15 months.", {"bullet": True}),
    ("Listening volume barely separates churners (8.4-9.7% across deciles), so payment signals matter more.", {"bullet": True})], size=16)
source(s, "outputs/sql_insights.md, survival_insights.md")

# ------------------------------------------------------------------ 4 approach
s = new_slide("23M payments and 410M listening logs (2015-17) feed one pipeline, from SQL to a copilot",
              "Data and approach",
              notes="Left to right. The key discipline is the cut-off: every feature uses data from before the 1st of the label "
                    "month, because 95-97% of users' label-month transactions already reveal the answer. The model is trained on "
                    "February and tested once on March.")
steps = [("1. Data", "KKBox: 6.8M members, 23M payments, 410M listening rows. DuckDB + Parquet."),
         ("2. Analytics", "10 SQL analyses: churn by segment, cohorts, North Star (MAPL)."),
         ("3. Survival", "Kaplan-Meier + Cox: when users leave, value of a save (Rs 2,007)."),
         ("4. Model", "LightGBM, 55 leak-free features. Train Feb, test Mar."),
         ("5. Explain", "SHAP reason codes, recalibration, 5 risk personas."),
         ("6. Act", "EV targeting, A/B design, Streamlit copilot, Tableau.")]
bw = (W - 2 * MARGIN - Inches(0.25) * 5) / 6
for i, (t, b) in enumerate(steps):
    box(s, MARGIN + i * (bw + Inches(0.25)), Inches(2.0), bw, Inches(2.6), t, b, BLUE if i < 4 else AQUA)
text(s, MARGIN, Inches(4.9), W - 2 * MARGIN, Inches(1.8), [
    ("Voice of customer: 51,641 Play Store reviews of 5 Indian music apps, topic-modelled with BERTopic and tagged by Gemini.", {"bullet": True}),
    ("Leakage guard: every feature is cut at the first day of the label month (checked: smallest gap is 1 day).", {"bullet": True}),
    ("Every AI feature has a non-AI fallback: keyword rules for reviews, templates for the copilot.", {"bullet": True})], size=16)
source(s, "outputs/data_quality_summary.md, model_results.md")

# ------------------------------------------------------------------ 5 who churns
s = new_slide("Users without auto-renew churn 2.5x as fast; payment method matters almost as much",
              "Who churns",
              notes="Survival view of new subscribers. Auto-renew off: 44% still subscribed after 12 months vs 68%. Method 38: 34% "
                    "vs 73% for method 41. Age looks important on raw curves but disappears once payment habits are controlled for: "
                    "target on behaviour, not demographics.")
picture(s, FIG / "05_km_by_group.png", MARGIN, Inches(1.8), w=Inches(8.0))
text(s, Inches(8.85), Inches(1.9), Inches(3.9), Inches(4.8), [
    ("Cox hazard ratios", {"bold": True, "size": 18}),
    ("Auto-renew off: 2.50x", {"bullet": True}),
    ("Rare payment method: 1.87x", {"bullet": True}),
    ("No listening in month 1: 1.25x", {"bullet": True}),
    ("Plan longer than 31 days: 0.45x", {"bullet": True}),
    ("Age 10-17, once payment is controlled: 0.90x", {"bullet": True}),
    ("So what: get auto-renew on at sign-up or first renewal, and move risky payment methods to the low-churn one.", {"bold": True, "space": 0})],
    size=16)
source(s, "1.1M new subscribers, Apr 2015 - Mar 2017; outputs/survival_insights.md")

# ------------------------------------------------------------------ 6 model
s = new_slide("The model finds 60.5% of churners in the riskiest 10% of users, ahead of every simple rule",
              "Churn model",
              notes="Out-of-time test on March 2017. The simple rule 'auto-renew off OR cancelled' already finds 49%, so be honest: "
                    "the model's edge is a full ranking, precision at the very top (73% in the top 5%), and a probability per user "
                    "for expected-value targeting. Calibration failed in the raw model because churn rose from 6.4% to 9.0%; a prior-shift "
                    "correction brings the worst decile gap to 1.6 points.")
order = ms.sort_values("Top 10 Pct Capture", ascending=False)
bar_chart(s, MARGIN, Inches(1.9), Inches(6.6), Inches(3.4), list(order.Model), list(order["Top 10 Pct Capture"]),
          [ORANGE if a == 1 else GREY for a in order["Is AI"]], '0%')
text(s, MARGIN, Inches(5.35), Inches(6.6), Inches(0.5), "Share of March churners found in the riskiest 10% of users", size=14, color=INK2)
text(s, Inches(7.5), Inches(1.9), Inches(5.2), Inches(4.8), [
    ("ROC-AUC 0.870, PR-AUC 0.600 (+121% vs the auto-renew rule)", {"bullet": True}),
    ("Top 5%: 73% of flagged users really churn", {"bullet": True}),
    ("Trained on Feb, tested once on Mar: no peeking", {"bullet": True}),
    ("Raw probabilities were too low (churn rose to 9.0%); a prior-shift fix cut the worst decile gap from 8.7 to 1.6 points", {"bullet": True}),
    ("Weak spot: auto-renew-on users churn rarely (4.5%) and only 24% of their churners reach the top 10%", {"bullet": True})],
    size=16)
source(s, "970,960 March 2017 users; outputs/model_results.md, explanations_insights.md")

# ------------------------------------------------------------------ 7 personas
s = new_slide("Five risk personas explain the top 30%; manual renewers alone hold half of all churners",
              "Why users are at risk",
              notes="Personas come from clustering users' SHAP explanations, so each group shares the same reasons. Expected loss "
                    "is probability times monthly price. Manual renewers are the obvious target: 111,950 users, 39% churn, "
                    "Rs 49.8 lakh a month expected loss.")
pe2 = pe.sort_values("Expected Loss Rs Lakh", ascending=False)
short = {"Manual renewers (auto-renew off)": "Manual renewers",
         "Auto-renewers on risky payment/price": "Auto-renewers, risky payment",
         "Recent cancellers": "Recent cancellers",
         "Manual renewers, irregular expiry dates": "Irregular expiry dates",
         "1-year-mark auto-renewers, barely listening": "1-year mark, barely listening"}
bar_chart(s, MARGIN, Inches(1.9), Inches(6.6), Inches(3.6), [short[p] for p in pe2.Persona],
          list(pe2["Expected Loss Rs Lakh"]), [ORANGE] * len(pe2), '"Rs "0.0" L"')
text(s, MARGIN, Inches(5.5), Inches(6.6), Inches(0.5), "Expected revenue loss per month by persona", size=14, color=INK2)
text(s, Inches(7.5), Inches(1.9), Inches(5.2), Inches(4.8), [
    ("Top SHAP drivers: auto-renew, payment method, days since last listened, tenure (spike near 1 year), price.", {"bullet": True}),
    (f"Manual renewers: {manual.Users:,.0f} users, {manual['Churn Rate']:.0%} churn, {manual['Share Of All Churners']:.0%} of all churners.", {"bullet": True}),
    ("Recent cancellers churn at 72%: catch them at the cancel screen.", {"bullet": True}),
    ("Every user gets 3 plain-English reason codes, e.g. 'Auto-renew was off on the last payment'.", {"bullet": True})],
    size=16)
source(s, "top 30% by risk (291,288 users, 80.9% of churners); outputs/personas.csv")

# ------------------------------------------------------------------ 8 voice of customer
s = new_slide("Reviews agree with the model: payment and auto-renew complaints are the ones most tied to leaving",
              "Voice of customer",
              notes="Real Play Store reviews of JioSaavn, Spotify, Gaana, Wynk and Amazon Music, so this is the Indian market today, "
                    "not KKBox users. Gemini tagged 2,197 one- and two-star reviews; I hand-labelled 50 and Gemini agreed on 88% "
                    "(keyword rules only 38%). Payment complaints are 29% at Gaana and have the highest 'I'm leaving' share (19%).")
picture(s, FIG / "08_themes_by_app.png", MARGIN, Inches(1.8), w=Inches(7.6))
text(s, Inches(8.45), Inches(1.9), Inches(4.3), Inches(4.8), [
    (f"{rv['reviews']:,} reviews; 51 BERTopic topics", {"bullet": True}),
    ("Gemini tags vs 50 hand labels: 88% agree (rules 38%)", {"bullet": True}),
    (f"{rv['leaving_share']:.0%} of negative reviews say they are leaving", {"bullet": True}),
    ("Payment & auto-renew: 19% of these say they are leaving, the highest of any product theme", {"bullet": True}),
    ("So what: make autopay trustworthy (reminders, one-tap UPI, no surprise charges) before discounting.", {"bold": True})],
    size=16)
source(s, "Google Play India, 2018-2026; outputs/review_insights.md")

# ------------------------------------------------------------------ 9 retention plan
s = new_slide("Spending Rs 5 lakh by expected value nets about Rs 67 lakh; a blanket discount loses money",
              "Retention plan",
              notes="EV = churn probability x offer effect x value of a saved subscriber (Rs 2,007) - cost. Offers: A = 30% off next "
                    "month for switching auto-renew on, B = a free month for very high risk, C = a Rs 0.50 nudge. Backtested on "
                    "March at a 15% base effect. At 5% the plan still nets Rs 24 lakh; on a margin basis it is 3.3x.")
picture(s, FIG / "09_plan_comparison.png", MARGIN, Inches(2.0), w=Inches(7.3))
text(s, Inches(8.1), Inches(1.9), Inches(4.6), Inches(4.8), [
    (f"Targets {plan['users']:,} users within Rs 5 lakh", {"bullet": True}),
    (f"About {plan['saves_on_actual_churners']:,.0f} subscribers saved; ROI {plan['roi']:.1f}x", {"bullet": True}),
    ("Offer A to manual renewers, B to cancellers, C nudges to auto-renewers", {"bullet": True}),
    (f"Blanket 30% off for everyone: -Rs {-blanket['net_inr'] / 1e7:.2f} crore", {"bullet": True}),
    ("At a 5% effect the plan still nets Rs 24 lakh", {"bullet": True})],
    size=16)
source(s, "March 2017 backtest, 15% offer effect assumed; outputs/retention_strategy.md")

# ------------------------------------------------------------------ 10 A/B test
s = new_slide("An 80/20 test on 16,978 targeted users can prove the effect in about 5-6 weeks",
              "Experiment design",
              notes="Primary metric: 30-day renewal after expiry, same definition as the labels. To detect a 10% relative drop from "
                    "21.8% churn at 80% power and 5% significance needs 13,582 treatment and 3,396 control users. Enrol for one "
                    "full week, then wait 30 days. The readout on the right is simulated to show the analysis, not a real result.")
kpi(s, MARGIN, Inches(1.9), Inches(3.0), f"{power8020['total']:,}", "users needed (13,582 treated, 3,396 control)", BLUE)
kpi(s, MARGIN, Inches(3.65), Inches(3.0), "5-6 weeks", "1 week enrolment + 30-day renewal window", INK)
kpi(s, MARGIN, Inches(5.4), Inches(3.0), "-5%", "ARPPU guardrail; plus complaints and opt-outs", INK)
picture(s, FIG / "09_ab_simulated.png", Inches(3.9), Inches(1.9), w=Inches(8.8))
text(s, Inches(3.9), Inches(5.1), Inches(8.8), Inches(1.6), [
    ("Simulated readout: churn 19.5% vs 22.1% (95% CI -3.1 to -2.1 points), SRM p = 0.92, ARPPU -2.7%: ship.", {"bullet": True}),
    ("Decision rule: ship only if the whole churn CI is below zero and every guardrail holds.", {"bullet": True})], size=16)
source(s, "statsmodels power analysis; outputs/ab_power.csv, ab_simulated_readout.csv (simulated)")

# ------------------------------------------------------------------ 11 copilot + dashboards
s = new_slide("A retention copilot explains each user and drafts the message; Tableau tracks the plan",
              "Tools for the team",
              notes="Streamlit app: pick a subscriber, see probability, persona, top 3 SHAP reasons and the offer's expected value. "
                    "Gemini writes a PM summary and a draft message in English or Hinglish from those facts only; if Gemini fails "
                    "a template takes over. Tableau has three dashboards: subscriber health, churn risk, retention plan and reviews.")
picture(s, FIG / "10_app_lookup.png", MARGIN, Inches(1.8), h=Inches(5.0))
text(s, Inches(6.9), Inches(1.9), Inches(5.8), Inches(4.8), [
    ("Streamlit copilot", {"bold": True, "size": 18}),
    ("Risk, persona, 3 reasons, SHAP chart and the best offer for each user", {"bullet": True}),
    ("Gemini writes the PM summary and a draft message in English or Hinglish", {"bullet": True}),
    ("Uses only the facts on the page; a template takes over if Gemini fails", {"bullet": True}),
    ("Tableau Public", {"bold": True, "size": 18}),
    ("Subscriber health, Churn risk & drivers, Retention plan & voice of customer", {"bullet": True}),
    ("Filters for segment, grouping, cost basis and offer effect", {"bullet": True})],
    size=16)
source(s, "app/streamlit_app.py, outputs/tableau/Tarang_dashboards.twbx")

# ------------------------------------------------------------------ 12 recommendation + limitations
s = new_slide("Recommendation: fix autopay friction and test targeted offers before scaling",
              "Next steps",
              notes="The ask is the A/B test. The biggest unknown is the offer effect: every rupee figure depends on it, so the "
                    "plan is shown at 5%, 15% and 25%. Be clear about the data: Taiwan 2015-17, anonymous payment IDs, one test month.")
text(s, MARGIN, Inches(1.85), Inches(6.0), Inches(5.0), [
    ("Do next", {"bold": True, "size": 18}),
    ("Weeks 1-6: run the 80/20 test on the EV-targeted list", {"bullet": True}),
    ("Now: pre-charge reminders and one-tap autopay (no discount needed)", {"bullet": True}),
    ("Now: save flow at the cancel screen (cancellers churn at 72%)", {"bullet": True}),
    ("Monthly: re-score and recalibrate to the latest churn rate", {"bullet": True}),
    ("If the test ships: scale to the full Rs 5 lakh budget, then test offer levels", {"bullet": True})], size=16)
text(s, Inches(6.9), Inches(1.85), Inches(5.85), Inches(5.0), [
    ("Limitations", {"bold": True, "size": 18}),
    ("Fictional app on KKBox data (Taiwan, 2015-17); NT$ x 0.8 = Rs", {"bullet": True}),
    ("Offer effects (5-25%) are assumptions until tested", {"bullet": True}),
    ("One out-of-time test month; churn level shifts month to month", {"bullet": True}),
    ("Payment method and channel are anonymous IDs", {"bullet": True}),
    ("Reviews are other apps' users, 2018-26: context, not cause", {"bullet": True})], size=16)
text(s, MARGIN, H - Inches(0.6), W - Inches(2.2), Inches(0.45),
     "Code and full method: github.com/AkarshSaroj/music-subscription-churn-prediction", size=14, color=INK2)
s.shapes[-1].text_frame.paragraphs[0].runs[0].hyperlink.address = REPO_URL

OUT.parent.mkdir(exist_ok=True)
prs.save(OUT)


# ------------------------------------------------------------------ overflow check (font metrics)
def check_overflow():
    from PIL import ImageFont
    reg = "/System/Library/Fonts/Supplemental/Arial.ttf"
    bold = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
    problems = []
    for slide_no, sl in enumerate(Presentation(OUT).slides, 1):
        for shp in sl.shapes:
            if not shp.has_text_frame or not shp.text_frame.text.strip():
                continue
            width_pt = Emu(shp.width - Inches(0.16)).pt
            used = 0.0
            for p in shp.text_frame.paragraphs:
                for r in p.runs:
                    size = r.font.size.pt
                    font = ImageFont.truetype(bold if r.font.bold else reg, int(size * 10))
                    lines, line = 1, ""
                    for word in r.text.split(" "):
                        trial = (line + " " + word).strip()
                        if font.getlength(trial) / 10 > width_pt and line:
                            lines += 1; line = word
                        else:
                            line = trial
                    used += lines * size * 1.2 + (p.space_after.pt if p.space_after else 0)
            avail = Emu(shp.height - Inches(0.1)).pt
            if used > avail + 2:
                problems.append((slide_no, shp.text_frame.text[:60].replace("\n", " / "), round(used), round(avail)))
    return problems


if __name__ == "__main__":
    probs = check_overflow()
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(prs.slides)} slides")
    for p in probs:
        print("  text may overflow:", p)
    print("  text under 14pt:", sum(1 for t in TEXTBOXES if t[2] < 14))
