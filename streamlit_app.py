import html
import json
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Pakistan Income Tax Calculator (FBR)",
    page_icon="🇵🇰",
    layout="wide",
    initial_sidebar_state="collapsed",
)

FISCAL_MONTHS = [
    "July", "August", "September", "October", "November", "December",
    "January", "February", "March", "April", "May", "June",
]

SLABS_PATH = Path(__file__).parent / "src" / "data" / "fbrSlabs.json"


@st.cache_data
def load_official_slabs():
    with open(SLABS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def fmt_pkr(amount: float) -> str:
    return f"Rs. {round(amount):,}"


def validate_budget_config(config: dict):
    if not isinstance(config, dict) or not config.get("id") or not config.get("label"):
        return False, "Configuration must include 'id' and 'label'."
    slabs = config.get("slabs")
    if not isinstance(slabs, list) or len(slabs) == 0:
        return False, "Configuration must include a non-empty 'slabs' list."
    for idx, slab in enumerate(slabs, start=1):
        if slab.get("min", -1) < 0:
            return False, f"Slab {idx}: 'min' must be >= 0."
        if slab.get("max") is not None and slab["max"] <= slab["min"]:
            return False, f"Slab {idx}: 'max' must be null or > 'min'."
        if not (0 <= slab.get("rate", -1) <= 1):
            return False, f"Slab {idx}: 'rate' must be between 0 and 1."
        if slab.get("fixedTax", -1) < 0:
            return False, f"Slab {idx}: 'fixedTax' must be >= 0."
    return True, None


def calculate_annual_tax(raw_income: float, fiscal_config: dict) -> dict:
    income = max(0.0, float(raw_income or 0))
    slabs = fiscal_config["slabs"]
    matched_idx = 0
    matched_slab = slabs[0]

    for i, slab in enumerate(slabs):
        within_upper = slab["max"] is None or income <= slab["max"]
        if income > slab["min"] and within_upper:
            matched_idx = i
            matched_slab = slab
            break
        if income == 0 and slab["min"] == 0:
            matched_idx = 0
            matched_slab = slab
            break

    excess = max(0.0, income - matched_slab["min"])
    base_tax = round(matched_slab["fixedTax"] + excess * matched_slab["rate"])

    surcharge_cfg = fiscal_config.get("surcharge", {})
    surcharge = 0
    if surcharge_cfg.get("enabled") and income > surcharge_cfg.get("threshold", 0):
        surcharge = round(base_tax * surcharge_cfg.get("rate", 0))

    total_tax = base_tax + surcharge
    return {
        "taxable_income": income,
        "base_tax": base_tax,
        "surcharge": surcharge,
        "total_tax": total_tax,
        "net_income": max(0, income - total_tax),
        "effective_rate": (total_tax / income) if income > 0 else 0.0,
        "marginal_rate": matched_slab["rate"],
        "slab_index": matched_idx,
        "slab_label": matched_slab["label"],
    }


def calculate_salary_and_bonuses(monthly_salary: float, exempt_allowances: float, bonuses: list, fiscal_config: dict) -> dict:
    annual_base = monthly_salary * 12
    clean_bonuses = [b for b in bonuses if b["amount"] > 0]
    total_bonuses = sum(b["amount"] for b in clean_bonuses)
    gross_annual = annual_base + total_bonuses

    taxable_salary_only = max(0.0, annual_base - exempt_allowances)
    taxable_total = max(0.0, gross_annual - exempt_allowances)

    salary_only_tax = calculate_annual_tax(taxable_salary_only, fiscal_config)
    total_tax_res = calculate_annual_tax(taxable_total, fiscal_config)
    total_bonus_tax = max(0, total_tax_res["total_tax"] - salary_only_tax["total_tax"])

    sorted_bonuses = sorted(clean_bonuses, key=lambda x: x["month_index"])
    running_bonus = 0.0
    prev_res = salary_only_tax
    bonus_breakdown = []

    for b in sorted_bonuses:
        running_bonus += b["amount"]
        next_res = calculate_annual_tax(taxable_salary_only + running_bonus, fiscal_config)
        tax_for_bonus = max(0, next_res["total_tax"] - prev_res["total_tax"])
        bonus_breakdown.append({
            "Bonus": b["label"],
            "Month": FISCAL_MONTHS[b["month_index"]],
            "month_index": b["month_index"],
            "Gross Bonus (PKR)": round(b["amount"]),
            "Tax on Bonus (PKR)": tax_for_bonus,
            "Net Bonus (PKR)": max(0, round(b["amount"]) - tax_for_bonus),
            "Effective Rate": f"{(tax_for_bonus / b['amount'] * 100):.2f}%" if b["amount"] > 0 else "0.00%",
            "Slab Impact": (
                f"Slab Jump → {int(next_res['marginal_rate'] * 100)}%"
                if next_res["slab_index"] > prev_res["slab_index"]
                else f"Same Slab ({int(next_res['marginal_rate'] * 100)}%)"
            ),
        })
        prev_res = next_res

    base_monthly_tax = round(salary_only_tax["total_tax"] / 12)
    schedule = []
    for m_idx, m_name in enumerate(FISCAL_MONTHS):
        m_bonuses = [b for b in bonus_breakdown if b["month_index"] == m_idx]
        bonus_paid = sum(b["Gross Bonus (PKR)"] for b in m_bonuses)
        bonus_tax = sum(b["Tax on Bonus (PKR)"] for b in m_bonuses)
        month_tax = base_monthly_tax + bonus_tax
        gross_pay = round(monthly_salary) + bonus_paid
        schedule.append({
            "Fiscal Month": m_name,
            "Base Salary (PKR)": round(monthly_salary),
            "Bonus Paid (PKR)": bonus_paid,
            "Tax Withheld (PKR)": month_tax,
            "Net Pay (PKR)": max(0, gross_pay - month_tax),
        })

    return {
        "annual_base": annual_base,
        "total_bonuses": total_bonuses,
        "bonus_count": len(clean_bonuses),
        "gross_annual": gross_annual,
        "salary_only_tax": salary_only_tax,
        "total_tax_res": total_tax_res,
        "total_bonus_tax": total_bonus_tax,
        "bonus_effective_rate": (total_bonus_tax / total_bonuses) if total_bonuses > 0 else 0.0,
        "monthly_base_tax": base_monthly_tax,
        "bonus_breakdown": bonus_breakdown,
        "schedule": schedule,
    }


def inject_custom_css():
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #f4f7f6;
            color: #13221c;
        }
        .block-container {
            max-width: 1320px;
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
        }
        .hero-banner {
            background: linear-gradient(135deg, #0b3b36 0%, #0f766e 65%, #115e59 100%);
            color: #ffffff;
            padding: 26px 30px;
            border-radius: 18px;
            margin-bottom: 20px;
            box-shadow: 0 6px 24px rgba(19, 34, 28, 0.08);
        }
        .hero-badges {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            margin-bottom: 10px;
        }
        .hero-badge-primary {
            background: rgba(255, 255, 255, 0.18);
            color: #ffffff;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
        }
        .hero-badge-accent {
            background: #fde68a;
            color: #78350f;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
        }
        .hero-banner h1 {
            margin: 4px 0 6px;
            font-size: 1.85rem;
            font-weight: 700;
            color: #ffffff;
        }
        .hero-banner p {
            margin: 0;
            color: rgba(255, 255, 255, 0.9);
            font-size: 0.96rem;
        }
        .savings-banner {
            background: #dcfce7;
            border: 1px solid #bbf7d0;
            color: #14532d;
            border-radius: 14px;
            padding: 16px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
            margin-bottom: 16px;
        }
        .savings-banner.neutral {
            background: #e0f2fe;
            border-color: #bae6fd;
            color: #0c4a6e;
        }
        .savings-eyebrow {
            display: block;
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            opacity: 0.85;
        }
        .savings-title {
            font-size: 1.12rem;
            font-weight: 700;
            margin-top: 2px;
        }
        .savings-metric {
            font-size: 1.4rem;
            font-weight: 800;
        }
        .year-card {
            background: #ffffff;
            border: 1px solid #dfe6e3;
            border-radius: 14px;
            padding: 18px;
            box-shadow: 0 6px 24px rgba(19, 34, 28, 0.05);
            margin-bottom: 14px;
        }
        .recent-card {
            border-top: 4px solid #0f766e;
        }
        .previous-card {
            border-top: 4px solid #0284c7;
        }
        .year-tag {
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 999px;
            text-transform: uppercase;
        }
        .tag-recent {
            background: #e6f4f1;
            color: #0b5c56;
        }
        .tag-previous {
            background: #e0f2fe;
            color: #0369a1;
        }
        .year-title {
            margin: 6px 0 2px;
            font-size: 1.18rem;
            font-weight: 700;
            color: #13221c;
        }
        .year-meta {
            margin: 0 0 12px;
            font-size: 0.82rem;
            color: #5a6d65;
        }
        .metrics-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
        }
        .metric-box {
            background: #f8faf9;
            border: 1px solid #dfe6e3;
            border-radius: 10px;
            padding: 10px 12px;
        }
        .metric-box.highlight {
            background: #e6f4f1;
            border-color: #99f6e4;
        }
        .metric-box.full {
            grid-column: 1 / -1;
        }
        .metric-label {
            font-size: 0.75rem;
            color: #5a6d65;
            display: block;
        }
        .metric-value {
            font-size: 1.04rem;
            font-weight: 700;
            color: #13221c;
            margin-top: 2px;
            display: block;
            white-space: nowrap;
        }
        .metric-sub {
            font-size: 0.74rem;
            color: #5a6d65;
            display: block;
            margin-top: 2px;
        }
        .bonus-summary-bar {
            margin-top: 10px;
            padding: 10px 12px;
            background: #e6f4f1;
            border-radius: 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.9rem;
            color: #0b5c56;
        }
        /* Style left input container */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: #ffffff;
            border-radius: 14px;
            border-color: #dfe6e3;
            box-shadow: 0 6px 24px rgba(19, 34, 28, 0.05);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_year_card_html(cfg: dict, res: dict, is_recent: bool) -> str:
    tag_cls = "tag-recent" if is_recent else "tag-previous"
    card_cls = "recent-card" if is_recent else "previous-card"
    tag_text = "Recent Year" if is_recent else "Previous Year"

    surcharge_cfg = cfg.get("surcharge", {})
    if res["total_tax_res"]["surcharge"] > 0:
        surcharge_line = (
            f"Includes {fmt_pkr(res['total_tax_res']['surcharge'])} surcharge "
            f"({int(surcharge_cfg.get('rate', 0) * 100)}%)"
        )
    elif surcharge_cfg.get("enabled"):
        surcharge_line = "9% surcharge applies above Rs. 10M"
    else:
        surcharge_line = "No surcharge (withdrawn in Finance Act 2026)"

    return f"""
    <div class="year-card {card_cls}">
      <span class="year-tag {tag_cls}">{tag_text}</span>
      <div class="year-title">{html.escape(cfg['label'])}</div>
      <div class="year-meta">{html.escape(cfg['taxYear'])} • {html.escape(cfg['financeAct'])}</div>
      <div class="metrics-grid">
        <div class="metric-box highlight">
          <span class="metric-label">Total Annual Tax (Salary + Bonuses)</span>
          <span class="metric-value">{fmt_pkr(res['total_tax_res']['total_tax'])}</span>
          <span class="metric-sub">Effective rate: {res['total_tax_res']['effective_rate'] * 100:.2f}%</span>
        </div>
        <div class="metric-box">
          <span class="metric-label">Net Annual Take-Home</span>
          <span class="metric-value">{fmt_pkr(res['total_tax_res']['net_income'])}</span>
          <span class="metric-sub">Gross: {fmt_pkr(res['gross_annual'])}</span>
        </div>
        <div class="metric-box">
          <span class="metric-label">Base Monthly Salary Tax</span>
          <span class="metric-value">{fmt_pkr(res['monthly_base_tax'])}/mo</span>
          <span class="metric-sub">Salary-only tax: {fmt_pkr(res['salary_only_tax']['total_tax'])}/yr</span>
        </div>
        <div class="metric-box">
          <span class="metric-label">Total Tax on Bonuses ({res['bonus_count']})</span>
          <span class="metric-value">{fmt_pkr(res['total_bonus_tax'])}</span>
          <span class="metric-sub">Bonus effective rate: {res['bonus_effective_rate'] * 100:.2f}%</span>
        </div>
        <div class="metric-box full">
          <span class="metric-label">Applicable Slab &amp; Surcharge Status</span>
          <span class="metric-value" style="white-space: normal;">{html.escape(res['total_tax_res']['slab_label'])} ({int(res['total_tax_res']['marginal_rate'] * 100)}% marginal)</span>
          <span class="metric-sub">{html.escape(surcharge_line)}</span>
        </div>
      </div>
    </div>
    """


# Initialize Session State
official_years = load_official_slabs()
if "recent_config" not in st.session_state:
    st.session_state.recent_config = official_years[0]
if "monthly_salary" not in st.session_state:
    st.session_state.monthly_salary = 250000
if "bonuses" not in st.session_state:
    st.session_state.bonuses = [
        {"label": "Q1 Performance Bonus", "month_index": 2, "amount": 150000},
        {"label": "Eid Bonus", "month_index": 5, "amount": 150000},
        {"label": "Mid-Year Bonus", "month_index": 8, "amount": 150000},
        {"label": "Annual Bonus", "month_index": 11, "amount": 300000},
    ]

inject_custom_css()

recent_cfg = st.session_state.recent_config
previous_cfg = official_years[1]

# Hero Header
st.markdown(
    f"""
    <div class="hero-banner">
      <div class="hero-badges">
        <span class="hero-badge-primary">Official FBR Salaried Slabs</span>
        <span class="hero-badge-accent">Active: {html.escape(recent_cfg['financeAct'])} ({html.escape(recent_cfg['id'])})</span>
      </div>
      <h1>Pakistan Income Tax Calculator</h1>
      <p>
        Compare <strong>Recent Year ({html.escape(recent_cfg['id'])})</strong> vs
        <strong>Previous Year ({html.escape(previous_cfg['id'])})</strong> with multi-bonus tax calculation
        (3–4+ payouts/year) and June budget slab override support.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)

left_col, right_col = st.columns([1, 1.85], gap="large")

with left_col:
    with st.container(border=True):
        st.subheader("1. Salary & Allowances")
        salary_mode = st.radio("Salary Input Mode", ["Monthly", "Annual"], horizontal=True)

        if salary_mode == "Monthly":
            monthly_val = st.number_input(
                "Monthly Gross Salary (PKR)",
                min_value=0,
                step=5000,
                value=int(st.session_state.monthly_salary),
            )
            st.session_state.monthly_salary = monthly_val
        else:
            annual_val = st.number_input(
                "Annual Base Salary (PKR)",
                min_value=0,
                step=50000,
                value=int(st.session_state.monthly_salary * 12),
            )
            st.session_state.monthly_salary = round(annual_val / 12)

        st.caption("Quick Salary Presets:")
        p_cols = st.columns(5)
        presets = [("100k", 100000), ("200k", 200000), ("300k", 300000), ("500k", 500000), ("900k", 900000)]
        for col, (lbl, val) in zip(p_cols, presets):
            if col.button(lbl, use_container_width=True):
                st.session_state.monthly_salary = val
                st.rerun()

        st.caption(f"Annual Base Salary: **{fmt_pkr(st.session_state.monthly_salary * 12)}**")

        exempt_allowances = st.number_input(
            "Annual Exempt Allowances / Deductions (PKR)",
            min_value=0,
            step=5000,
            value=0,
            help="e.g., Exempt medical allowance (up to 10% of basic salary) or approved Zakat deductions.",
        )

        st.divider()
        st.subheader("2. Bonuses (3–4× a Year)")
        b_col1, b_col2, b_col3, b_col4 = st.columns(4)
        if b_col1.button("+ Add", use_container_width=True, type="primary"):
            st.session_state.bonuses.append({
                "label": f"Bonus #{len(st.session_state.bonuses) + 1}",
                "month_index": 11,
                "amount": 100000,
            })
            st.rerun()
        if b_col2.button("3×", use_container_width=True):
            b = max(100000, round(st.session_state.monthly_salary))
            st.session_state.bonuses = [
                {"label": "Eid-ul-Fitr Bonus", "month_index": 2, "amount": b},
                {"label": "Mid-Year Bonus", "month_index": 5, "amount": b},
                {"label": "Annual Bonus", "month_index": 11, "amount": round(b * 1.5)},
            ]
            st.rerun()
        if b_col3.button("4×", use_container_width=True):
            b = max(100000, round(st.session_state.monthly_salary))
            st.session_state.bonuses = [
                {"label": "Q1 Bonus", "month_index": 2, "amount": round(b * 0.5)},
                {"label": "Q2 / Eid Bonus", "month_index": 5, "amount": round(b * 0.75)},
                {"label": "Q3 Bonus", "month_index": 8, "amount": round(b * 0.5)},
                {"label": "Q4 Annual Bonus", "month_index": 11, "amount": b},
            ]
            st.rerun()
        if b_col4.button("Clear", use_container_width=True):
            st.session_state.bonuses = []
            st.rerun()

        remove_idx = None
        for i, b in enumerate(st.session_state.bonuses):
            c1, c2, c3, c4 = st.columns([1.4, 1.1, 1.1, 0.4])
            b["label"] = c1.text_input("Label", value=b["label"], key=f"lbl_{i}", label_visibility="collapsed")
            b["month_index"] = c2.selectbox(
                "Month",
                options=list(range(12)),
                format_func=lambda idx: FISCAL_MONTHS[idx][:3],
                index=b["month_index"],
                key=f"mo_{i}",
                label_visibility="collapsed",
            )
            b["amount"] = c3.number_input(
                "Amount",
                min_value=0,
                step=5000,
                value=int(b["amount"]),
                key=f"amt_{i}",
                label_visibility="collapsed",
            )
            if c4.button("×", key=f"del_{i}", use_container_width=True):
                remove_idx = i

        if remove_idx is not None:
            st.session_state.bonuses.pop(remove_idx)
            st.rerun()

        total_bonus_val = sum(b["amount"] for b in st.session_state.bonuses if b["amount"] > 0)
        active_bonus_cnt = sum(1 for b in st.session_state.bonuses if b["amount"] > 0)
        st.markdown(
            f"""
            <div class="bonus-summary-bar">
              <span>Total Annual Bonuses (<strong>{active_bonus_cnt}</strong>):</span>
              <strong>{fmt_pkr(total_bonus_val)}</strong>
            </div>
            """,
            unsafe_allow_html=True,
        )

# Calculate Results
recent_res = calculate_salary_and_bonuses(
    st.session_state.monthly_salary, exempt_allowances, st.session_state.bonuses, recent_cfg
)
prev_res = calculate_salary_and_bonuses(
    st.session_state.monthly_salary, exempt_allowances, st.session_state.bonuses, previous_cfg
)

with right_col:
    saved = prev_res["total_tax_res"]["total_tax"] - recent_res["total_tax_res"]["total_tax"]
    if saved > 0:
        banner_cls = "savings-banner"
        headline = f"You save {fmt_pkr(saved)}/year in {recent_cfg['id']} compared to {previous_cfg['id']}"
        metric_txt = f"−{fmt_pkr(saved)} tax"
    elif saved < 0:
        banner_cls = "savings-banner neutral"
        headline = f"{recent_cfg['id']} tax is {fmt_pkr(abs(saved))}/year higher than {previous_cfg['id']}"
        metric_txt = f"+{fmt_pkr(abs(saved))} tax"
    else:
        banner_cls = "savings-banner neutral"
        headline = f"Tax liability is identical between {recent_cfg['id']} and {previous_cfg['id']}"
        metric_txt = "Rs. 0 diff"

    st.markdown(
        f"""
        <div class="{banner_cls}">
          <div>
            <span class="savings-eyebrow">Year-over-Year Comparison ({html.escape(recent_cfg['id'])} vs {html.escape(previous_cfg['id'])})</span>
            <div class="savings-title">{html.escape(headline)}</div>
          </div>
          <div class="savings-metric">{html.escape(metric_txt)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_recent, c_prev = st.columns(2, gap="medium")
    with c_recent:
        st.markdown(render_year_card_html(recent_cfg, recent_res, is_recent=True), unsafe_allow_html=True)
    with c_prev:
        st.markdown(render_year_card_html(previous_cfg, prev_res, is_recent=False), unsafe_allow_html=True)

    with st.container(border=True):
        view_choice = st.radio(
            "Viewing breakdown for:",
            [recent_cfg["label"], previous_cfg["label"]],
            horizontal=True,
            key="breakdown_year",
        )
        active_res = recent_res if view_choice == recent_cfg["label"] else prev_res
        active_cfg = recent_cfg if view_choice == recent_cfg["label"] else previous_cfg

        tab_bonuses, tab_schedule, tab_slabs, tab_budget = st.tabs([
            "Bonus-by-Bonus Tax",
            "12-Month Fiscal Schedule",
            "Official FBR Slabs",
            "June Budget / Edit Slabs",
        ])

        with tab_bonuses:
            if active_res["bonus_breakdown"]:
                df_bonuses = pd.DataFrame(active_res["bonus_breakdown"]).drop(columns=["month_index"])
                st.dataframe(df_bonuses, use_container_width=True, hide_index=True)
            else:
                st.info("Add one or more bonuses on the left to see per-bonus marginal tax and slab-jump impact.")

        with tab_schedule:
            df_sched = pd.DataFrame(active_res["schedule"])
            st.dataframe(df_sched, use_container_width=True, hide_index=True)

        with tab_slabs:
            st.caption(active_cfg.get("notes", ""))
            slabs_rows = [
                {
                    "Slab": i + 1,
                    "Annual Taxable Income": s["label"],
                    "Fixed Tax (PKR)": s["fixedTax"],
                    "Rate on Excess": f"{int(s['rate'] * 100)}%",
                    "Status": "Your Bracket" if i == active_res["total_tax_res"]["slab_index"] else "",
                }
                for i, s in enumerate(active_cfg["slabs"])
            ]
            st.dataframe(pd.DataFrame(slabs_rows), use_container_width=True, hide_index=True)

        with tab_budget:
            st.markdown(
                "Pakistan's Federal Budget is announced each **June** and takes effect **July 1**. "
                "Paste updated slab JSON below to calculate immediately with the latest rates."
            )
            edited_json = st.text_area(
                "Recent Fiscal Year Slab JSON",
                value=json.dumps(st.session_state.recent_config, indent=2),
                height=300,
            )
            b1, b2 = st.columns(2)
            if b1.button("Apply Budget Rates", type="primary"):
                try:
                    parsed = json.loads(edited_json)
                    ok, err = validate_budget_config(parsed)
                    if ok:
                        st.session_state.recent_config = parsed
                        st.success("Updated recent fiscal year slabs!")
                        st.rerun()
                    else:
                        st.error(err)
                except Exception as exc:
                    st.error(f"Invalid JSON: {exc}")
            if b2.button("Reset to Official FBR Slabs"):
                st.session_state.recent_config = official_years[0]
                st.success("Reset to official Finance Act 2026 slabs.")
                st.rerun()
