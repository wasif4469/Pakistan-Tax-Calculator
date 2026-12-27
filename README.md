# Pakistan Income Tax Calculator (FBR) — Recent & Previous Fiscal Years

A dual-interface (**Web App** + **Streamlit Cloud App**) income tax calculator built around official **Federal Board of Revenue (FBR)** salaried tax slabs for **Pakistan**. It compares the **Recent Fiscal Year (`FY 2026–27` / Finance Act 2026)** against the **Previous Fiscal Year (`FY 2025–26` / Finance Act 2025)**, calculates marginal tax on **multiple bonuses (3–4× or more per year)**, and supports instant **June Federal Budget** slab updates.

---

## What This App Does

1. **Official FBR Fiscal Year Comparison (`FY 2026–27` vs `FY 2025–26`)**
   - Side-by-side calculation of annual tax, monthly base tax, effective tax rate, net take-home pay, and year-over-year tax savings.
   - Automatically handles the **Finance Act 2026** changes (reduced mid-tier rates `20%` / `25%`, expanded `35%` threshold to Rs. 7M, and withdrawal of the `9%` high-earner surcharge) versus **Finance Act 2025** (`23%` / `30%` slabs and `9%` surcharge above Rs. 10M).

2. **Multi-Bonus Tax Calculation (3–4× Bonuses a Year)**
   - Add any number of bonuses (with quick presets for **3× Bonuses** and **4× Quarterly Bonuses**), each with a label, payout month (July–June fiscal year), and PKR amount.
   - Calculates exact **marginal tax attributable to each bonus** (`Tax(Salary + Cumulative Bonuses) − Tax(Salary + Previous Bonuses)`), net bonus take-home, and flags **slab jumps** when a bonus pushes your income into a higher tax bracket.
   - Generates a **12-Month Fiscal Payroll Schedule** (July–June) showing monthly base tax plus bonus withholding in the payout months.

3. **June Budget / Future Rate Change Support**
   - Includes an in-app **June Budget / Edit Slabs** editor (in both the Web App and Streamlit App) so newly announced June budget rates can be pasted as JSON and applied immediately without waiting for a code release.

---

## Official FBR Salaried Slabs Included

### Recent Year: FY 2026–27 (Tax Year 2027 — Finance Act 2026)
| Annual Taxable Salary (PKR) | Tax Rate / Formula |
| :--- | :--- |
| Up to Rs. 600,000 | 0% |
| Rs. 600,001 – Rs. 1,200,000 | 1% of excess over Rs. 600,000 |
| Rs. 1,200,001 – Rs. 2,200,000 | Rs. 6,000 + 11% of excess over Rs. 1,200,000 |
| Rs. 2,200,001 – Rs. 3,200,000 | Rs. 116,000 + 20% of excess over Rs. 2,200,000 |
| Rs. 3,200,001 – Rs. 4,100,000 | Rs. 316,000 + 25% of excess over Rs. 3,200,000 |
| Rs. 4,100,001 – Rs. 5,600,000 | Rs. 541,000 + 29% of excess over Rs. 4,100,000 |
| Rs. 5,600,001 – Rs. 7,000,000 | Rs. 976,000 + 32% of excess over Rs. 5,600,000 |
| Above Rs. 7,000,000 | Rs. 1,424,000 + 35% of excess over Rs. 7,000,000 |
| **High-Earner Surcharge** | **0%** (withdrawn in Finance Act 2026) |

### Previous Year: FY 2025–26 (Tax Year 2026 — Finance Act 2025)
| Annual Taxable Salary (PKR) | Tax Rate / Formula |
| :--- | :--- |
| Up to Rs. 600,000 | 0% |
| Rs. 600,001 – Rs. 1,200,000 | 1% of excess over Rs. 600,000 |
| Rs. 1,200,001 – Rs. 2,200,000 | Rs. 6,000 + 11% of excess over Rs. 1,200,000 |
| Rs. 2,200,001 – Rs. 3,200,000 | Rs. 116,000 + 23% of excess over Rs. 2,200,000 |
| Rs. 3,200,001 – Rs. 4,100,000 | Rs. 346,000 + 30% of excess over Rs. 3,200,000 |
| Above Rs. 4,100,000 | Rs. 616,000 + 35% of excess over Rs. 4,100,000 |
| **High-Earner Surcharge** | **9%** on income tax if taxable income exceeds Rs. 10,000,000 |

---

## Project Structure

```text
├── index.html                   # Standalone Web App UI
├── styles.css                   # Web App styling
├── server.mjs                   # Zero-dependency Node.js static server
├── streamlit_app.py             # Python Streamlit app for free cloud hosting
├── requirements.txt             # Python dependencies for Streamlit Cloud
├── src/
│   ├── app.js                   # Web App controller & rendering
│   ├── taxEngine.js             # Pure FBR tax & multi-bonus calculation engine
│   └── data/
│       ├── fbrSlabs.json        # Official FBR slab data (shared with Streamlit)
│       └── fbrSlabs.js          # Official FBR slab data (ES module for Web App)
├── tests/
│   └── taxEngine.test.mjs       # Unit & slab-sync tests (node --test)
└── .github/workflows/ci.yml     # GitHub Actions CI verification
```

---

## Run Locally

### Option 1: Zero-Dependency Node Web App
```bash
npm start
# Open http://127.0.0.1:3000
```

Run unit tests:
```bash
npm test
```

### Option 2: Streamlit App (Python)
```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

---

## Deploy for Free on Streamlit Community Cloud

1. Push this repository to your GitHub account.
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **New app** and select:
   - **Repository:** `<your-username>/<your-repo-name>`
   - **Branch:** `main`
   - **Main file path:** `streamlit_app.py`
4. Click **Deploy** — Streamlit Cloud will install `requirements.txt` and publish your app on a free `*.streamlit.app` URL.

---

## What Happens If Tax Calculations Change in Future Budgets?

In Pakistan, the Federal Budget is announced every **June** and takes effect on **July 1**. Because this app separates tax rules from calculation logic:

1. **Immediate Use (No Code Deploy Needed):**
   - Open the **June Budget / Edit Slabs** modal (Web App) or tab (Streamlit App), paste the updated slab JSON, and click **Apply Budget Rates**.
2. **Permanent Repo Update (Auto-Updates Live Site):**
   - Add the new fiscal year block to `src/data/fbrSlabs.json` and `src/data/fbrSlabs.js` (shifting the current recent year to previous).
   - Run `npm test` to verify all slab boundaries and JSON sync.
   - Commit and `git push` to GitHub — **GitHub Actions** automatically verifies the tests, and **Streamlit Community Cloud** automatically redeploys your live app within ~1 minute.
