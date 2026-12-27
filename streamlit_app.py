import json
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Pakistan Income Tax Calculator (FBR)",
    page_icon="🇵🇰",
    layout="wide",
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
        "gross_annual": gross_annual,
        "salary_only_tax": salary_only_tax,
        "total_tax_res": total_tax_res,
        "total_bonus_tax": total_bonus_tax,
        "monthly_base_tax": base_monthly_tax,
        "bonus_breakdown": bonus_breakdown,
        "schedule": schedule,
    }


official_years = load_official_slabs()
if "recent_config" not in st.session_state:
    st.session_state.recent_config = official_years[0]
if "bonuses" not in st.session_state:
    st.session_state.bonuses = [
        {"label": "Q1 Performance Bonus", "month_index": 2, "amount": 150000},
        {"label": "Eid Bonus", "month_index": 5, "amount": 150000},
        {"label": "Mid-Year Bonus", "month_index": 8, "amount": 150000},
        {"label": "Annual Bonus", "month_index": 11, "amount": 300000},
    ]

recent_cfg = st.session_state.recent_config
previous_cfg = official_years[1]

st.title("🇵🇰 Pakistan Income Tax Calculator (FBR)")
st.caption(
    f"Official FBR Salaried Slabs — **{recent_cfg['label']} ({recent_cfg['financeAct']})** "
    f"vs **{previous_cfg['label']} ({previous_cfg['financeAct']})** • Multi-Bonus & June Budget Ready"
)

# Sidebar Inputs
with st.sidebar:
    st.header("1. Salary & Allowances")
    salary_mode = st.radio("Input Mode", ["Monthly", "Annual"], horizontal=True)
    if salary_mode == "Monthly":
        monthly_salary = st.number_input("Monthly Gross Salary (PKR)", min_value=0, step=5000, value=250000)
    else:
        annual_input = st.number_input("Annual Base Salary (PKR)", min_value=0, step=50000, value=3000000)
        monthly_salary = annual_input / 12

    exempt_allowances = st.number_input(
        "Annual Exempt Allowances / Deductions (PKR)",
        min_value=0,
        step=5000,
        value=0,
        help="e.g., Exempt medical allowance or approved Zakat deductions.",
    )

    st.divider()
    st.header("2. Bonuses (3–4× a Year)")
    col_p1, col_p2, col_p3 = st.columns(3)
    if col_p1.button("3× Bonuses"):
        b = max(100000, round(monthly_salary))
        st.session_state.bonuses = [
            {"label": "Eid Bonus", "month_index": 2, "amount": b},
            {"label": "Mid-Year Bonus", "month_index": 5, "amount": b},
            {"label": "Annual Bonus", "month_index": 11, "amount": round(b * 1.5)},
        ]
    if col_p2.button("4× Quarterly"):
        b = max(100000, round(monthly_salary))
        st.session_state.bonuses = [
            {"label": "Q1 Bonus", "month_index": 2, "amount": round(b * 0.5)},
            {"label": "Q2 / Eid Bonus", "month_index": 5, "amount": round(b * 0.75)},
            {"label": "Q3 Bonus", "month_index": 8, "amount": round(b * 0.5)},
            {"label": "Q4 Annual Bonus", "month_index": 11, "amount": b},
        ]
    if col_p3.button("Clear"):
        st.session_state.bonuses = []

    bonus_count = st.number_input(
        "Number of Bonuses",
        min_value=0,
        max_value=12,
        value=len(st.session_state.bonuses),
        step=1,
    )
    while len(st.session_state.bonuses) < bonus_count:
        st.session_state.bonuses.append({
            "label": f"Bonus #{len(st.session_state.bonuses) + 1}",
            "month_index": 11,
            "amount": 100000,
        })
    if len(st.session_state.bonuses) > bonus_count:
        st.session_state.bonuses = st.session_state.bonuses[:bonus_count]

    for i, b in enumerate(st.session_state.bonuses):
        with st.expander(f"{b['label']} — {fmt_pkr(b['amount'])}", expanded=(i < 4)):
            b["label"] = st.text_input("Label", value=b["label"], key=f"lbl_{i}")
            b["month_index"] = st.selectbox(
                "Payout Month",
                options=list(range(12)),
                format_func=lambda idx: FISCAL_MONTHS[idx],
                index=b["month_index"],
                key=f"mo_{i}",
            )
            b["amount"] = st.number_input("Amount (PKR)", min_value=0, step=5000, value=int(b["amount"]), key=f"amt_{i}")

# Calculate Both Years
recent_res = calculate_salary_and_bonuses(monthly_salary, exempt_allowances, st.session_state.bonuses, recent_cfg)
prev_res = calculate_salary_and_bonuses(monthly_salary, exempt_allowances, st.session_state.bonuses, previous_cfg)

saved = prev_res["total_tax_res"]["total_tax"] - recent_res["total_tax_res"]["total_tax"]
if saved > 0:
    st.success(f"**Year-over-Year Savings:** You save **{fmt_pkr(saved)}/year** in {recent_cfg['id']} compared to {previous_cfg['id']}.")
elif saved < 0:
    st.info(f"**Year-over-Year Difference:** {recent_cfg['id']} tax is **{fmt_pkr(abs(saved))}/year** higher than {previous_cfg['id']}.")
else:
    st.info(f"Tax liability is identical between {recent_cfg['id']} and {previous_cfg['id']}.")

col1, col2 = st.columns(2)
for col, cfg, res in [(col1, recent_cfg, recent_res), (col2, previous_cfg, prev_res)]:
    with col:
        st.subheader(f"{cfg['label']}")
        st.caption(f"{cfg['taxYear']} • {cfg['financeAct']}")
        m1, m2 = st.columns(2)
        m1.metric("Total Annual Tax", fmt_pkr(res["total_tax_res"]["total_tax"]), f"Effective: {res['total_tax_res']['effective_rate']*100:.2f}%")
        m2.metric("Net Annual Take-Home", fmt_pkr(res["total_tax_res"]["net_income"]), f"Gross: {fmt_pkr(res['gross_annual'])}")
        m3, m4 = st.columns(2)
        m3.metric("Base Monthly Tax", f"{fmt_pkr(res['monthly_base_tax'])}/mo")
        m4.metric("Total Bonus Tax", fmt_pkr(res["total_bonus_tax"]))
        st.caption(f"**Slab:** {res['total_tax_res']['slab_label']} ({int(res['total_tax_res']['marginal_rate']*100)}% marginal)")

tab_bonuses, tab_schedule, tab_slabs, tab_budget = st.tabs([
    "Bonus-by-Bonus Tax",
    "12-Month Fiscal Schedule",
    "Official FBR Slabs",
    "June Budget / Edit Slabs",
])

view_choice = st.radio(
    "Breakdown Fiscal Year",
    [recent_cfg["label"], previous_cfg["label"]],
    horizontal=True,
    key="breakdown_year",
)
active_res = recent_res if view_choice == recent_cfg["label"] else prev_res
active_cfg = recent_cfg if view_choice == recent_cfg["label"] else previous_cfg

with tab_bonuses:
    if active_res["bonus_breakdown"]:
        df_bonuses = pd.DataFrame(active_res["bonus_breakdown"]).drop(columns=["month_index"])
        st.dataframe(df_bonuses, use_container_width=True, hide_index=True)
    else:
        st.info("Add bonuses in the sidebar to see per-bonus marginal tax and slab-jump analysis.")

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
            "Rate on Excess": f"{int(s['rate']*100)}%",
            "Status": "Your Bracket" if i == active_res["total_tax_res"]["slab_index"] else "",
        }
        for i, s in enumerate(active_cfg["slabs"])
    ]
    st.dataframe(pd.DataFrame(slabs_rows), use_container_width=True, hide_index=True)

with tab_budget:
    st.markdown(
        "Pakistan's Federal Budget is announced each **June** and takes effect **July 1**. "
        "If tax slabs change, paste the updated JSON below to calculate immediately with the latest rates."
    )
    edited_json = st.text_area(
        "Recent Fiscal Year Slab JSON",
        value=json.dumps(st.session_state.recent_config, indent=2),
        height=320,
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
