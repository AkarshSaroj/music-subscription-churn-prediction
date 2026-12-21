"""Step 11: generate the Tableau Public workbook (3 dashboards) from the CSV extracts.

Writes outputs/tableau/Tarang_dashboards.twbx: a packaged workbook with the CSVs and Hyper extracts embedded,
so it opens on any machine with Tableau Public (File > Open, or double-click). Also writes
outputs/tableau/Tarang_dashboards.twb, which reads outputs/tableau/ directly.

Dashboards (1366 x 768):
  A Subscriber health          4 headline tiles, subscribers / revenue / churn by month, cohort retention heatmap,
                               churn by segment (Segment type selector)
  B Churn risk & drivers       4 tiles, predicted vs actual churn by risk decile, model vs rules, SHAP drivers,
                               persona expected loss, 12-month retention by group (Grouping selector)
  C Retention plan & voice     4 tiles, plan comparison (Basis and Offer effect selectors), targeting mix by
    of customer                persona and offer, complaint themes by app from Play Store reviews

The XML generator is adapted from the M5 project (same author), which follows the format of the workbooks
that ship with Tableau Public 2026.3 (version 18.1). Run scripts/11_tableau_extracts.py first, then:
    .venv/bin/python scripts/11_build_tableau_workbook.py
"""
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
import zipfile

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "outputs" / "tableau"
TWB, TWBX = SRC / "Tarang_dashboards.twb", SRC / "Tarang_dashboards.twbx"
PACKED_DIR = "Data/tableau"
EXTRACT_DIR = SRC / "extracts"          # .hyper extracts (Tableau Public only opens extract-based workbooks)
PACKED_EXTRACT_DIR = "Data/Extracts"

AI, GREY, LGREY, DARK, TEXT2 = "#257de0", "#7f7f7f", "#bfbfbf", "#333333", "#666666"
ORANGE, AQUA = "#f47230", "#00b894"
CAPTIONS: dict = {}
W, H = 1366, 768
PCT1, PCT0, NUM3 = "p0.0%", "p0%", "n#,##0.000"
LAKH = 'c"Rs "#,##0.0" L"'  # columns are already in lakh (Rs 1,00,000)

# ------------------------------------------------------------------ data sources
# id, caption, csv file, {column: default-format}, {column: role override}, calculated fields
DATASOURCES = {
    "KP": ("Headline KPIs", "kpis.csv", {}, {}, {}),
    "MO": ("Monthly KPIs", "monthly_kpis.csv", {"Paying Subscribers": "n#,##0", "Revenue Rs Crore": 'c"Rs "#,##0.0" cr"',
                                               "Monthly Churn Rate": PCT1, "MAPL Share Of Payers": PCT0, "ARPPU Rs": 'c"Rs "#,##0'}, {}, {}),
    "CO": ("Cohort retention", "cohort_retention.csv", {"Retention": PCT0}, {"Months Since Start": "dim"}, {}),
    "SG": ("Churn by segment", "churn_by_segment.csv", {"Churn Rate": PCT1, "Revenue At Risk Rs": 'c"Rs "#,##0'}, {}, {}),
    "SV": ("Survival by group", "survival_by_group.csv", {"Retention 3 Months": PCT0, "Retention 12 Months": PCT0}, {}, {}),
    "RD": ("Risk deciles", "risk_deciles.csv", {"Churn Rate": PCT0, "Expected Loss Rs": 'c"Rs "#,##0'}, {"Risk Decile": "dim"}, {}),
    "MS": ("Model scorecard", "model_scorecard.csv", {"Top 10 Pct Capture": PCT0, "ROC AUC": NUM3, "PR AUC": NUM3}, {"Is AI": "dim"}, {}),
    "DR": ("Churn drivers", "drivers.csv", {"Mean Abs SHAP": "n#,##0.00"}, {}, {}),
    "PE": ("Personas", "personas.csv", {"Churn Rate": PCT0, "Avg Probability": PCT0, "Share Of All Churners": PCT0,
                                        "Expected Loss Rs Lakh": LAKH, "Revenue At Risk Rs Lakh": LAKH, "Users": "n#,##0", "Churners": "n#,##0"}, {}, {}),
    "RP": ("Retention plans", "retention_plans.csv", {"Net Rs Lakh": 'c"Rs "#,##0.0" L";"-Rs "#,##0.0" L"', "ROI": 'n#,##0.0"x";-#,##0.0"x"',
                                                      "Cost Rs Lakh": 'c"Rs "#,##0.0" L"', "Users": "n#,##0", "Saves": "n#,##0"}, {"Is Targeted": "dim"}, {}),
    "TM": ("Targeting mix", "targeting_mix.csv", {"Users": "n#,##0", "Cost Rs": 'c"Rs "#,##0'}, {}, {}),
    "RT": ("Review themes", "review_themes.csv", {"Share": PCT0}, {}, {}),
}
if not (SRC / "review_themes.csv").exists():
    DATASOURCES.pop("RT")
DS_NAME = {k: f"federated.tm{k.lower()}0000000000000000000000" for k in DATASOURCES}
CALC_ID = {}  # caption -> internal name


def calc_name(caption: str) -> str:
    if caption not in CALC_ID:
        CALC_ID[caption] = f"Calculation_{1000000000000000 + len(CALC_ID) * 1111}"
    return CALC_ID[caption]


def a(v) -> str:
    return quoteattr(str(v))


def infer_columns(csv: Path) -> list[tuple[str, str]]:
    df = pd.read_csv(csv, nrows=5000)
    cols = []
    for c in df.columns:
        if c == "Date":
            t = "date"
        elif pd.api.types.is_integer_dtype(df[c]):
            t = "integer"
        elif pd.api.types.is_float_dtype(df[c]):
            t = "real" if df[c].notna().any() else "string"
        else:
            t = "string"
        cols.append((c, t))
    return cols


COLUMNS = {k: infer_columns(SRC / v[1]) for k, v in DATASOURCES.items()}


def col_meta(ds: str, field: str) -> tuple[str, str, str]:
    """(datatype, role, type) of a field."""
    calcs = DATASOURCES[ds][4]
    if field in calcs:
        return calcs[field][:3]
    dtype = dict(COLUMNS[ds])[field]
    if DATASOURCES[ds][3].get(field) == "dim":
        return dtype, "dimension", "ordinal"
    if dtype in ("integer", "real"):
        return dtype, "measure", "quantitative"
    return dtype, "dimension", "nominal"


def internal(ds: str, field: str) -> str:
    return calc_name(field) if field in DATASOURCES[ds][4] else field


def column_xml(ds: str, field: str, indent: str = "      ") -> str:
    dtype, role, typ = col_meta(ds, field)
    fmt = DATASOURCES[ds][2].get(field)
    attrs = f"datatype={a(dtype)} name={a('[' + internal(ds, field) + ']')} role={a(role)} type={a(typ)}"
    if field in DATASOURCES[ds][4]:
        formula = DATASOURCES[ds][4][field][3]
        return (f"{indent}<column caption={a(CAPTIONS.get(ds, {}).get(field, field))} {attrs}>\n"
                f"{indent}  <calculation class='tableau' formula={a(formula)} />\n{indent}</column>\n")
    if fmt:
        attrs = f"datatype={a(dtype)} default-format={a(fmt)} name={a('[' + field + ']')} role={a(role)} type={a(typ)}"
    if role == "measure":
        attrs = "aggregation='Sum' " + attrs
    cap = CAPTIONS.get(ds, {}).get(field)
    if cap:
        attrs = f"caption={a(cap)} " + attrs
    return f"{indent}<column {attrs} />\n"


SHEETS: list = []


def palette_xml(ds: str) -> tuple[str, str]:
    """Colour maps live in the data source (as Tableau saves them), keyed by field instance."""
    maps = {}
    for sh in SHEETS:
        if sh.ds == ds:
            for ref, mp in sh.colors.items():
                maps.setdefault(ref.split("].[", 1)[1][:-1], {}).update(mp)
    if not maps:
        return "", ""
    out = []
    for inst in maps:
        deriv, fld, kind = inst.split(":", 2)
        typ = {"qk": "quantitative", "ok": "ordinal", "nk": "nominal"}[kind]
        out.append(f"      <column-instance column={a('[' + fld + ']')} derivation={a(DERIV[deriv])} "
                   f"name={a('[' + inst + ']')} pivot='key' type={a(typ)} />\n")
    inst_xml, out = "".join(out), []
    out.append("      <style>\n        <style-rule element='mark'>\n")
    for inst, mp in maps.items():
        out.append(f"          <encoding attr='color' field={a('[' + inst + ']')} type='palette'>\n")
        out += [f"            <map to={a(h)}>\n              <bucket>{escape(chr(34) + k + chr(34))}</bucket>\n"
                "            </map>\n" for k, h in mp.items()]
        out.append("          </encoding>\n")
    out.append("        </style-rule>\n      </style>\n")
    return inst_xml, "".join(out)


def datasource_xml(ds: str, packaged: bool) -> str:
    caption, fname, _, _, calcs = DATASOURCES[ds]
    directory = PACKED_DIR if packaged else str(SRC)
    conn = f"textscan.tm{ds.lower()}"
    table = fname.replace(".csv", "#csv")
    cols = "".join(
        f"            <column datatype={a(t)} name={a(c)} ordinal='{i}' />\n" for i, (c, t) in enumerate(COLUMNS[ds]))
    out = [f"    <datasource caption={a(caption)} inline='true' name={a(DS_NAME[ds])} version='18.1'>\n",
           "      <connection class='federated'>\n        <named-connections>\n",
           f"          <named-connection caption={a(fname)} name={a(conn)}>\n",
           f"            <connection class='textscan' directory={a(directory)} filename={a(fname)} password='' server='' />\n",
           "          </named-connection>\n        </named-connections>\n",
           f"        <relation connection={a(conn)} name={a(fname)} table={a('[' + table + ']')} type='table'>\n",
           "          <columns character-set='UTF-8' header='yes' locale='en_US' separator=','>\n",
           cols.replace("            ", "            "),
           "          </columns>\n        </relation>\n      </connection>\n",
           "      <aliases enabled='yes' />\n"]
    for c, _ in COLUMNS[ds]:
        out.append(column_xml(ds, c))
    for c in calcs:
        out.append(column_xml(ds, c))
    inst, style = palette_xml(ds)
    out.append(inst)                        # order Tableau requires: column*, column-instance*, extract, style
    out.append(extract_xml(ds, packaged))
    out.append(style)
    out.append("    </datasource>\n")
    return "".join(out)


PARAMS = {}


# ------------------------------------------------------------------ sheets
DERIV = {"none": "None", "sum": "Sum", "avg": "Avg", "attr": "Attribute", "min": "Min", "max": "Max"}


def param_columns(indent: str) -> str:
    out = []
    for name, (default, members) in PARAMS.items():
        out.append(f"{indent}<column caption={a(name)} datatype='string' name={a('[' + name + ']')} "
                   f"param-domain-type='list' role='measure' type='nominal' value={a(chr(34) + default + chr(34))}>\n")
        out.append(f"{indent}  <calculation class='tableau' formula={a(chr(34) + default + chr(34))} />\n")
        out.append(f"{indent}  <members>\n")
        out += [f"{indent}    <member value={a(chr(34) + m + chr(34))} />\n" for m in members]
        out.append(f"{indent}  </members>\n{indent}</column>\n")
    return "".join(out)


# ------------------------------------------------------------------ sheets
DERIV = {"none": "None", "sum": "Sum", "avg": "Avg", "attr": "Attribute", "min": "Min", "max": "Max"}


class Sheet:
    def __init__(self, name, ds, mark, title=None, aggregate=True):
        self.name, self.ds, self.mark, self.title, self.aggregate = name, ds, mark, title, aggregate
        self.instances = {}      # field instance name -> (field, deriv, kind)
        self.rows, self.cols = [], []
        self.encodings = []      # (attr, ref)
        self.filters = []        # xml strings
        self.slices = []
        self.sorts = []
        self.colors = {}         # ref -> {value: hex}
        self.label = None        # list of runs
        self.mark_color = None
        self.show_labels = False
        self.styles = []         # extra worksheet style-rule xml
        self.tooltip = None
        self.uses_params = False

    def f(self, field, deriv="none", kind=None):
        """Reference to a field instance, e.g. [ds].[sum:Units:qk]."""
        if kind is None:
            dtype, role, typ = col_meta(self.ds, field)
            kind = "qk" if (role == "measure" or deriv != "none") and typ == "quantitative" else (
                "ok" if typ == "ordinal" else "nk")
            if deriv in ("sum", "avg", "min", "max"):
                kind = "qk"
        name = f"{deriv}:{internal(self.ds, field)}:{kind}"
        self.instances[name] = (field, deriv, kind)
        return f"[{DS_NAME[self.ds]}].[{name}]"

    def filter_members(self, field, values, kind=None):
        ref = self.f(field, "none", kind)
        level = ref.split("].[", 1)[1][:-1]
        q = lambda v: v if isinstance(v, bool) or str(v).lstrip("-").isdigit() else '"' + str(v) + '"'
        vals = [("true" if v else "false") if isinstance(v, bool) else q(v) for v in values]
        if len(vals) == 1:
            gf = (f"<groupfilter function='member' level={a('[' + level + ']')} member={a(vals[0])} "
                  "user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate' />")
        else:
            inner = "".join(f"<groupfilter function='member' level={a('[' + level + ']')} member={a(v)} />" for v in vals)
            gf = (f"<groupfilter function='union' user:ui-domain='database' user:ui-enumeration='inclusive' "
                  f"user:ui-marker='enumerate'>{inner}</groupfilter>")
        self.filters.append(f"<filter class='categorical' column={a(ref)}>{gf}</filter>")
        self.slices.append(ref)

    def filter_all(self, field):
        ref = self.f(field)
        level = ref.split("].[", 1)[1][:-1]
        self.filters.append(f"<filter class='categorical' column={a(ref)}><groupfilter function='level-members' "
                            f"level={a('[' + level + ']')} user:ui-enumeration='all' user:ui-marker='enumerate' />"
                            "</filter>")
        self.slices.append(ref)
        return ref

    def xml(self) -> str:
        ds = DS_NAME[self.ds]
        dep = []
        used = sorted({fld for fld, _, _ in self.instances.values()})
        for fld in used:
            dep.append(column_xml(self.ds, fld, "            "))
        for name, (fld, deriv, kind) in sorted(self.instances.items()):
            typ = {"qk": "quantitative", "ok": "ordinal", "nk": "nominal"}[kind]
            dname = "User" if fld in DATASOURCES[self.ds][4] and deriv != "none" else DERIV[deriv]
            dep.append(f"            <column-instance column={a('[' + internal(self.ds, fld) + ']')} derivation={a(dname)} "
                       f"name={a('[' + name + ']')} pivot='key' type={a(typ)} />\n")
        params = ""
        if self.uses_params:
            params = ("          <datasource-dependencies datasource='Parameters'>\n" +
                      param_columns("            ") + "          </datasource-dependencies>\n")
        title = ""
        if self.title:
            title = ("      <layout-options>\n        <title>\n          <formatted-text>\n"
                     f"            <run bold='true' fontsize='11'>{escape(self.title)}</run>\n"
                     "          </formatted-text>\n        </title>\n      </layout-options>\n")
        enc = "".join(f"              <{attr} column={a(ref)} />\n" for attr, ref in self.encodings)
        label = ""
        if self.label:
            runs = "".join(f"<run{''.join(f' {k}={a(v)}' for k, v in r[1].items())}>{escape(r[0]).replace(chr(10), '&#10;')}</run>"
                           for r in self.label)
            label = f"            <customized-label>\n              <formatted-text>{runs}</formatted-text>\n            </customized-label>\n"
        tip = ""
        if self.tooltip:
            runs = "".join(f"<run{''.join(f' {k}={a(v)}' for k, v in r[1].items())}>{escape(r[0])}</run>"
                           for r in self.tooltip)
            tip = f"            <customized-tooltip>\n              <formatted-text>{runs}</formatted-text>\n            </customized-tooltip>\n"
        mark_fmt = []
        if self.show_labels or self.label:
            mark_fmt.append("<format attr='mark-labels-show' value='true' /><format attr='mark-labels-cull' value='true' />")
        if self.mark_color:
            mark_fmt.append(f"<format attr='mark-color' value={a(self.mark_color)} />")
        pane_style = ""
        if mark_fmt:
            pane_style = ("            <style>\n              <style-rule element='mark'>" + "".join(mark_fmt) +
                          "</style-rule>\n            </style>\n")
        colors = ""
        style = "        <style />\n"
        if colors or self.styles:
            style = ("        <style>\n" + (f"          <style-rule element='mark'>{colors}</style-rule>\n" if colors else "") +
                     "".join(self.styles) + "        </style>\n")
        slices = ""
        if self.slices:
            slices = "          <slices>\n" + "".join(f"            <column>{s}</column>\n" for s in self.slices) + "          </slices>\n"
        rows = " / ".join(self.rows)
        cols = " / ".join(self.cols)
        rows = f"({rows})" if len(self.rows) > 1 else rows
        cols = f"({cols})" if len(self.cols) > 1 else cols
        dsl = f"            <datasource caption={a(DATASOURCES[self.ds][0])} name={a(ds)} />\n"
        if self.uses_params:
            dsl += "            <datasource name='Parameters' />\n"
        return (f"    <worksheet name={a(self.name)}>\n{title}      <table>\n        <view>\n"
                f"          <datasources>\n{dsl}          </datasources>\n{params}"
                f"          <datasource-dependencies datasource={a(ds)}>\n{''.join(dep)}          </datasource-dependencies>\n"
                + "".join(f"          {x}\n" for x in self.filters) + "".join(f"          {x}\n" for x in self.sorts)
                + slices + f"          <aggregation value={a('true' if self.aggregate else 'false')} />\n        </view>\n"
                + style +
                f"        <panes>\n          <pane>\n            <view>\n              <breakdown value='auto' />\n            </view>\n"
                f"            <mark class={a(self.mark)} />\n            <encodings>\n{enc}            </encodings>\n"
                f"{label}{tip}{pane_style}          </pane>\n        </panes>\n"
                f"        <rows>{rows}</rows>\n        <cols>{cols}</cols>\n      </table>\n    </worksheet>\n")


def _uuid(s: str) -> str:
    import hashlib
    h = hashlib.md5(s.encode()).hexdigest().upper()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def kpi_tile(name, metric, caption, color=AI):
    s = Sheet(name, "KP", "Text")
    ref = s.f("Display", "attr")
    s.encodings.append(("text", ref))
    s.label = [(f"<{ref}>", {"bold": "true", "fontcolor": color, "fontsize": "24"}),
               ("Æ\n", {}), (caption, {"fontcolor": TEXT2, "fontsize": "9"})]
    s.styles.append("          <style-rule element='cell'><format attr='text-align' value='center' />"
                    "<format attr='vertical-align' value='center' /></style-rule>\n")
    s.filter_members("Metric", [metric])
    return s


def build_sheets() -> list[Sheet]:
    S = []
    kp = {r.Metric: r.Caption for r in pd.read_csv(SRC / "kpis.csv").itertuples()}
    for m in kp:
        S.append(kpi_tile(f"KPI {m}", m, kp[m], DARK if m in ("Churn March", "Revenue at risk") else AI))

    # ---- A: subscriber health
    for nm, fld, title, col in [("Subscribers by month", "Paying Subscribers", "Paying subscribers grew 22% in 13 months", AI),
                                ("Revenue by month", "Revenue Rs Crore", "Monthly revenue (Rs crore) grew more slowly: ARPPU fell", AI),
                                ("Churn by month", "Monthly Churn Rate", "Monthly churn rate (rebuilt from transactions)", ORANGE),
                                ("MAPL by month", "MAPL Share Of Payers", "North Star: share of payers active 10+ days", AQUA)]:
        s = Sheet(nm, "MO", "Line", title)
        date, val = s.f("Date", "none", "qk"), s.f(fld, "sum")
        s.cols, s.rows = [date], [val]
        s.mark_color = col
        s.tooltip = [("<" + date + ">\n" + fld + ": <" + val + ">", {})]
        S.append(s)

    s = Sheet("Cohort retention", "CO", "Square", "Cohort retention: share of each first-payment cohort still paying")
    mon, coh, val = s.f("Months Since Start", "none", "ok"), s.f("Cohort"), s.f("Retention", "avg")
    s.cols, s.rows = [mon], [coh]
    s.encodings.append(("color", val))
    s.tooltip = [("Cohort <" + coh + ">, month <" + mon + ">\nStill paying: <" + val + ">", {})]
    S.append(s)

    s = Sheet("Churn by segment", "SG", "Bar", "March 2017 churn rate by segment (pick a segment type)")
    s.filter_members("Segment Type", ["Payment method"])
    segf, val = s.f("Segment"), s.f("Churn Rate", "avg")
    s.rows, s.cols = [segf], [val]
    s.encodings.append(("text", val)); s.show_labels = True; s.mark_color = ORANGE
    s.sorts.append(f"<sort class='computed' column={a(segf)} direction='DESC' using={a(val)} />")
    s.encodings.append(("tooltip", s.f("Users", "sum")))
    S.append(s)

    # ---- B: churn risk & drivers
    s = Sheet("Risk deciles", "RD", "Bar", "Predicted vs actual churn by risk decile, March 2017 (1 = riskiest)")
    dec, ser, val = s.f("Risk Decile", "none", "ok"), s.f("Series"), s.f("Churn Rate", "sum")
    s.cols, s.rows = [dec, ser], [val]
    s.encodings += [("color", ser)]
    s.colors[ser] = {"Actual": GREY, "Predicted": AI}
    S.append(s)

    s = Sheet("Model vs baselines", "MS", "Bar", "Churners caught in the riskiest 10%: model vs simple rules")
    mod, val = s.f("Model"), s.f("Top 10 Pct Capture", "sum")
    s.rows, s.cols = [mod], [val]
    isai = s.f("Is AI", "none", "ok")
    s.encodings += [("color", isai), ("text", val)]
    s.colors[isai] = {"1": AI, "0": LGREY}
    s.show_labels = True
    s.sorts.append(f"<sort class='computed' column={a(mod)} direction='DESC' using={a(val)} />")
    S.append(s)

    s = Sheet("Churn drivers", "DR", "Bar", "What drives churn risk (mean |SHAP|, random March users)")
    drv, val = s.f("Driver"), s.f("Mean Abs SHAP", "sum")
    s.rows, s.cols = [drv], [val]
    s.encodings += [("text", val), ("tooltip", s.f("Family", "attr"))]
    s.show_labels = True; s.mark_color = AI
    s.sorts.append(f"<sort class='computed' column={a(drv)} direction='DESC' using={a(val)} />")
    S.append(s)

    s = Sheet("Persona loss", "PE", "Bar", "Risk personas (top 30% by risk): expected revenue loss per month")
    per, val = s.f("Persona"), s.f("Expected Loss Rs Lakh", "sum")
    s.rows, s.cols = [per], [val]
    s.encodings += [("text", val), ("tooltip", s.f("Churn Rate", "sum")), ("tooltip", s.f("Users", "sum")), ("tooltip", s.f("Main Reason", "attr"))]
    s.show_labels = True; s.mark_color = ORANGE
    s.sorts.append(f"<sort class='computed' column={a(per)} direction='DESC' using={a(val)} />")
    S.append(s)

    s = Sheet("Persona churn", "PE", "Bar", "Persona churn rate")
    per, val = s.f("Persona"), s.f("Churn Rate", "sum")
    s.rows, s.cols = [per], [val]
    s.encodings.append(("text", val)); s.show_labels = True; s.mark_color = GREY
    s.sorts.append(f"<sort class='computed' column={a(per)} direction='DESC' using={a(s.f('Expected Loss Rs Lakh', 'sum'))} />")
    S.append(s)

    s = Sheet("Retention by group", "SV", "Bar", "Still subscribed 12 months after first payment (Kaplan-Meier)")
    s.filter_members("Grouping", ["Payment method"])
    grp, val = s.f("Group"), s.f("Retention 12 Months", "sum")
    s.rows, s.cols = [grp], [val]
    s.encodings += [("text", val), ("tooltip", s.f("Median Months", "sum"))]
    s.show_labels = True; s.mark_color = AQUA
    s.sorts.append(f"<sort class='computed' column={a(grp)} direction='ASC' using={a(val)} />")
    S.append(s)

    # ---- C: retention plan & voice of customer
    s = Sheet("Plan comparison", "RP", "Bar", "Net value of each plan for one month's renewals (Rs lakh)")
    s.filter_members("Basis", ["Revenue"]); s.filter_members("Offer Effect", ["15%"])
    pl, val = s.f("Plan"), s.f("Net Rs Lakh", "sum")
    s.rows, s.cols = [pl], [val]
    tg = s.f("Is Targeted", "none", "ok")
    s.encodings += [("color", tg), ("text", val), ("tooltip", s.f("ROI", "sum")), ("tooltip", s.f("Cost Rs Lakh", "sum"))]
    s.colors[tg] = {"1": AI, "0": LGREY}
    s.show_labels = True
    s.sorts.append(f"<sort class='computed' column={a(pl)} direction='DESC' using={a(val)} />")
    S.append(s)

    s = Sheet("Targeting mix", "TM", "Bar", "Who the Rs 5 lakh plan contacts, and with which offer")
    per, val, off = s.f("Persona"), s.f("Users", "sum"), s.f("Offer")
    s.rows, s.cols = [per], [val]
    s.encodings += [("color", off), ("text", val), ("tooltip", s.f("Cost Rs", "sum")), ("tooltip", s.f("Actual Churn Rate", "sum"))]
    s.colors[off] = {"A: 30% off next month": AI, "B: free month": ORANGE, "C: nudge": AQUA}
    s.show_labels = True
    s.sorts.append(f"<sort class='computed' column={a(per)} direction='DESC' using={a(val)} />")
    S.append(s)

    if "RT" in DATASOURCES:
        s = Sheet("Review themes", "RT", "Square", "Main complaint in 1-2 star Play Store reviews of Indian music apps (share per app)")
        app, th, val = s.f("App"), s.f("Theme"), s.f("Share", "sum")
        s.cols, s.rows = [app], [th]
        s.encodings += [("color", val), ("text", val)]
        s.show_labels = True
        s.sorts.append(f"<sort class='computed' column={a(th)} direction='DESC' using={a(val)} />")
        S.append(s)
    return S


# ------------------------------------------------------------------ dashboards
def zone_px(x, y, w, h):
    return (f"x='{round(x / W * 100000)}' y='{round(y / H * 100000)}' "
            f"w='{round(w / W * 100000)}' h='{round(h / H * 100000)}'")


class Dash:
    def __init__(self, name, title, subtitle):
        self.name, self.zones, self.zid, self.params, self.sheet_names = name, [], 10, False, []
        self.text(title, 12, 8, W - 24, 34, 17, True)
        self.text(subtitle, 12, 42, W - 24, 22, 10, False, TEXT2)

    def _id(self):
        self.zid += 1
        return self.zid

    def text(self, txt, x, y, w, h, size=10, bold=False, color="#1a1a1a"):
        b = " bold='true'" if bold else ""
        self.zones.append(f"<zone {zone_px(x, y, w, h)} id='{self._id()}' type-v2='text'><formatted-text>"
                          f"<run{b} fontcolor={a(color)} fontsize='{size}'>{escape(txt)}</run></formatted-text></zone>")

    def sheet(self, name, x, y, w, h, title=True):
        self.sheet_names.append(name)
        self.zones.append(f"<zone {zone_px(x, y, w, h)} id='{self._id()}' name={a(name)} show-title={a(str(title).lower())} />")

    def filt(self, sheet, ref, x, y, w, h, mode="checkdropdown"):
        self.zones.append(f"<zone {zone_px(x, y, w, h)} id='{self._id()}' mode={a(mode)} name={a(sheet)} param={a(ref)} "
                          "type-v2='filter' values='relevant' />")

    def legend(self, sheet, ref, x, y, w, h):
        self.zones.append(f"<zone {zone_px(x, y, w, h)} id='{self._id()}' leg-item-layout='horz' name={a(sheet)} "
                          f"pane-specification-id='0' param={a(ref)} show-title='false' type-v2='color' />")

    def param(self, pname, x, y, w, h):
        self.params = True
        self.zones.append(f"<zone {zone_px(x, y, w, h)} id='{self._id()}' mode='compact' param={a('[Parameters].[' + pname + ']')} "
                          "type-v2='paramctrl' />")

    def xml(self):
        deps = "      <datasources />\n"
        if self.params:
            deps = ("      <datasources>\n        <datasource name='Parameters' />\n      </datasources>\n"
                    "      <datasource-dependencies datasource='Parameters'>\n" + param_columns("        ") +
                    "      </datasource-dependencies>\n")
        inner = "".join(f"          {z}\n" for z in self.zones)
        return (f"    <dashboard name={a(self.name)}>\n"
                f"      <style />\n      <size maxheight='{H}' maxwidth='{W}' minheight='{H}' minwidth='{W}' />\n{deps}"
                f"      <zones>\n        <zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>\n{inner}"
                f"        </zone>\n      </zones>\n    </dashboard>\n")


def build_dashboards(sheets) -> list[Dash]:
    kp = list(pd.read_csv(SRC / "kpis.csv").Metric)
    bw = (W - 24 - 3 * 10) / 4

    A = Dash("Subscriber health", "Subscriber health: 1.22M payers, but March 2017 churn hit 9.0%",
             "Fictional app on the real KKBox dataset (Taiwan, 2015-17), amounts in Rs · monthly view Feb 2015 to Feb 2017")
    for i, m in enumerate(kp[0:4]):
        A.sheet(f"KPI {m}", 12 + i * (bw + 10), 68, bw, 84, title=False)
    A.sheet("Subscribers by month", 12, 160, 440, 220)
    A.sheet("Revenue by month", 462, 160, 440, 220)
    A.sheet("Churn by month", 912, 160, 442, 220)
    A.sheet("Cohort retention", 12, 388, 760, 372)
    A.filt("Churn by segment", f"[{DS_NAME['SG']}].[none:Segment Type:nk]", 784, 388, 570, 50, mode="dropdown")
    A.sheet("Churn by segment", 784, 440, 570, 320)

    B = Dash("Churn risk & drivers", "Churn risk: the riskiest 10% of users hold 61% of churners",
             "LightGBM trained on Feb 2017 renewals, tested once on Mar 2017 · probabilities recalibrated to the month's churn rate")
    for i, m in enumerate(kp[4:8]):
        B.sheet(f"KPI {m}", 12 + i * (bw + 10), 68, bw, 84, title=False)
    B.sheet("Risk deciles", 12, 160, 560, 290)
    B.legend("Risk deciles", f"[{DS_NAME['RD']}].[none:Series:nk]", 12, 452, 560, 26)
    B.sheet("Model vs baselines", 584, 160, 380, 290)
    B.sheet("Churn drivers", 974, 160, 380, 600)
    B.sheet("Persona loss", 12, 484, 560, 276)
    B.filt("Retention by group", f"[{DS_NAME['SV']}].[none:Grouping:nk]", 584, 458, 380, 50, mode="dropdown")
    B.sheet("Retention by group", 584, 510, 380, 250)

    C = Dash("Retention plan & voice of customer", "Retention plan: Rs 5 lakh of targeted offers nets about Rs 67 lakh",
             "Expected value = p x offer effect x saved-subscriber value (Rs 2,007) - offer cost · backtested on March 2017 · reviews: Google Play, India")
    for i, m in enumerate(kp[8:12]):
        C.sheet(f"KPI {m}", 12 + i * (bw + 10), 68, bw, 84, title=False)
    C.filt("Plan comparison", f"[{DS_NAME['RP']}].[none:Basis:nk]", 12, 160, 270, 50, mode="dropdown")
    C.filt("Plan comparison", f"[{DS_NAME['RP']}].[none:Offer Effect:nk]", 292, 160, 270, 50, mode="dropdown")
    C.sheet("Plan comparison", 12, 212, 560, 250)
    C.sheet("Targeting mix", 12, 470, 560, 260)
    C.legend("Targeting mix", f"[{DS_NAME['TM']}].[none:Offer:nk]", 12, 734, 560, 26)
    if "RT" in DATASOURCES:
        C.sheet("Review themes", 584, 160, 770, 600)
    return [A, B, C]


CARDS = ("      <cards>\n        <edge name='left'>\n          <strip size='160'>\n"
         "            <card type='pages' />\n            <card type='filters' />\n            <card type='marks' />\n"
         "          </strip>\n        </edge>\n        <edge name='top'>\n          <strip size='2147483647'>\n"
         "            <card type='columns' />\n          </strip>\n          <strip size='2147483647'>\n"
         "            <card type='rows' />\n          </strip>\n          <strip size='31'>\n"
         "            <card type='title' />\n          </strip>\n        </edge>\n      </cards>\n")


ZOOM: dict = {}   # every sheet: entire view (fits its box, no scrollbars)


def viewpoints_xml(d) -> str:
    names = d.sheet_names
    vps = "".join(f"        <viewpoint name={a(n)}>\n          <zoom type={a(ZOOM[n])} />\n        </viewpoint>\n"
                  if n in ZOOM else f"        <viewpoint name={a(n)}>\n          <zoom type='entire-view' />\n        </viewpoint>\n"
                  for n in names)
    return f"      <viewpoints>\n{vps}      </viewpoints>\n"


def windows_xml(sheets, dashes) -> str:
    out = ["  <windows source-height='30'>\n"]
    for d in reversed(dashes):   # Tableau opens on the last dashboard window: the Executive overview
        mx = " maximized='true'" if d is dashes[0] else ""
        out.append(f"    <window class='dashboard'{mx} name={a(d.name)}>\n"
                   + viewpoints_xml(d) + "      <active id='-1' />\n"
                   "      <device-preview>\n        <device name='iPad' type='Tablet' />\n      </device-preview>\n"
                   "    </window>\n")
    for s in sheets:
        out.append(f"    <window class='worksheet' hidden='true' name={a(s.name)}>\n" + CARDS + "    </window>\n")
    out.append("  </windows>\n")
    return "".join(out)


def workbook_xml(packaged: bool) -> str:
    sheets = build_sheets()
    SHEETS[:] = sheets
    dashes = build_dashboards(sheets)
    ds = "".join(datasource_xml(k, packaged) for k in DATASOURCES)
    params = ("    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>\n"
              "      <aliases enabled='yes' />\n" + param_columns("      ") + "    </datasource>\n")
    return ("<?xml version='1.0' encoding='utf-8' ?>\n\n"
            "<workbook locale='en_US' source-build='2026.3.2' source-platform='mac' version='18.1' "
            "xmlns:user='http://www.tableausoftware.com/xml/user'>\n"
            "  <preferences>\n    <preference name='ui.encoding.shelf.height' value='24' />\n"
            "    <preference name='ui.shelf.height' value='26' />\n  </preferences>\n"
            "  <style-theme name='smooth' />\n"
            f"  <datasources>\n{params}{ds}  </datasources>\n"
            "  <worksheets>\n" + "".join(s.xml() for s in sheets) + "  </worksheets>\n"
            "  <dashboards>\n" + "".join(d.xml() for d in dashes) + "  </dashboards>\n"
            + windows_xml(sheets, dashes) + "</workbook>\n")


HYPER_TYPES = {"date": "date", "integer": "big_int", "real": "double", "string": "text"}


def hyper_name(ds: str) -> str:
    return DATASOURCES[ds][1].replace(".csv", ".hyper")


def extract_xml(ds: str, packaged: bool) -> str:
    db = f"{PACKED_EXTRACT_DIR}/{hyper_name(ds)}" if packaged else str(EXTRACT_DIR / hyper_name(ds))
    rows = ROW_COUNTS.get(ds, 0)
    return ("      <extract count='-1' enabled='true' units='records'>\n"
            f"        <connection access_mode='readonly' author-locale='en_US' class='hyper' dbname={a(db)} "
            "default-settings='yes' schema='Extract' sslmode='' tablename='Extract' "
            "update-time='12/20/2026 12:00:00 PM' username='tableau_internal_user'>\n"
            "          <relation name='Extract' table='[Extract].[Extract]' type='table' />\n"
            "          <refresh>\n            <refresh-event add-from-file-path='' increment-value='%null%' "
            f"refresh-type='create' rows-inserted='{rows}' timestamp-start='2026-12-20 12:00:00.000' />\n"
            "          </refresh>\n        </connection>\n      </extract>\n")


ROW_COUNTS: dict[str, int] = {}


def build_extracts() -> None:
    """One .hyper per CSV, table "Extract"."Extract", same column names and types as the text connection."""
    from tableauhyperapi import (Connection, CreateMode, HyperProcess, SqlType, TableDefinition, TableName,
                                 Telemetry, escape_string_literal)
    EXTRACT_DIR.mkdir(exist_ok=True)
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hyper:
        for ds, (_, fname, *_r) in DATASOURCES.items():
            path = EXTRACT_DIR / hyper_name(ds)
            table = TableDefinition(TableName("Extract", "Extract"), [
                TableDefinition.Column(c, getattr(SqlType, HYPER_TYPES[t])()) for c, t in COLUMNS[ds]])
            with Connection(hyper.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as con:
                con.catalog.create_schema("Extract")
                con.catalog.create_table(table)
                n = con.execute_command(f"COPY {table.table_name} FROM {escape_string_literal(str(SRC / fname))} "
                                        "WITH (format csv, header true, null '')")
            ROW_COUNTS[ds] = n


def main() -> None:
    build_extracts()
    TWB.write_text(workbook_xml(packaged=False), encoding="utf-8")
    packed = workbook_xml(packaged=True)
    with zipfile.ZipFile(TWBX, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Tarang_dashboards.twb", packed)
        for k, v in DATASOURCES.items():
            z.write(SRC / v[1], f"{PACKED_DIR}/{v[1]}")
            z.write(EXTRACT_DIR / hyper_name(k), f"{PACKED_EXTRACT_DIR}/{hyper_name(k)}")
    print(f"Wrote {TWB.relative_to(ROOT)} and {TWBX.relative_to(ROOT)} ({TWBX.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
