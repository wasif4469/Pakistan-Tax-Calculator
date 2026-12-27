import { OFFICIAL_FISCAL_YEARS, FISCAL_MONTHS } from './data/fbrSlabs.js';
import { compareFiscalYears, validateBudgetConfig } from './taxEngine.js';

const STORAGE_KEY = 'pk_fbr_recent_budget_override_v1';

const pkrFormatter = new Intl.NumberFormat('en-PK', {
  maximumFractionDigits: 0
});

function formatPKR(amount) {
  return `Rs. ${pkrFormatter.format(Math.round(amount || 0))}`;
}

function formatPct(rate) {
  return `${((rate || 0) * 100).toFixed(2)}%`;
}

function loadRecentConfig() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return structuredClone(OFFICIAL_FISCAL_YEARS[0]);
    const parsed = JSON.parse(raw);
    const check = validateBudgetConfig(parsed);
    return check.valid ? parsed : structuredClone(OFFICIAL_FISCAL_YEARS[0]);
  } catch {
    return structuredClone(OFFICIAL_FISCAL_YEARS[0]);
  }
}

const state = {
  salaryMode: 'monthly', // 'monthly' | 'annual'
  monthlySalary: 250000,
  exemptAllowances: 0,
  bonuses: [
    { id: 'b1', label: 'Q1 Performance Bonus', monthIndex: 2, amount: 150000 },
    { id: 'b2', label: 'Eid Bonus', monthIndex: 5, amount: 150000 },
    { id: 'b3', label: 'Mid-Year Bonus', monthIndex: 8, amount: 150000 },
    { id: 'b4', label: 'Annual Bonus', monthIndex: 11, amount: 300000 }
  ],
  activeTab: 'bonuses', // 'bonuses' | 'schedule' | 'slabs'
  viewYear: 'recent', // 'recent' | 'previous'
  recentConfig: loadRecentConfig(),
  previousConfig: structuredClone(OFFICIAL_FISCAL_YEARS[1])
};

// DOM Elements
const salaryInput = document.getElementById('salaryInput');
const salaryLabel = document.getElementById('salaryLabel');
const annualBaseHint = document.getElementById('annualBaseHint');
const exemptInput = document.getElementById('exemptInput');
const modeMonthlyBtn = document.getElementById('modeMonthlyBtn');
const modeAnnualBtn = document.getElementById('modeAnnualBtn');
const bonusListEl = document.getElementById('bonusList');
const bonusCountText = document.getElementById('bonusCountText');
const totalBonusText = document.getElementById('totalBonusText');

const savingsBanner = document.getElementById('savingsBanner');
const savingsHeadline = document.getElementById('savingsHeadline');
const savingsMetric = document.getElementById('savingsMetric');

const recentYearTitle = document.getElementById('recentYearTitle');
const recentYearMeta = document.getElementById('recentYearMeta');
const recentMetrics = document.getElementById('recentMetrics');
const previousYearTitle = document.getElementById('previousYearTitle');
const previousYearMeta = document.getElementById('previousYearMeta');
const previousMetrics = document.getElementById('previousMetrics');

const budgetStatusBadge = document.getElementById('budgetStatusBadge');
const viewRecentBtn = document.getElementById('viewRecentBtn');
const viewPreviousBtn = document.getElementById('viewPreviousBtn');
const tabContent = document.getElementById('tabContent');

// Modal elements
const budgetModal = document.getElementById('budgetModal');
const budgetJsonInput = document.getElementById('budgetJsonInput');
const budgetJsonError = document.getElementById('budgetJsonError');

function renderBonusList() {
  bonusListEl.innerHTML = '';

  if (state.bonuses.length === 0) {
    bonusListEl.innerHTML =
      '<div class="empty-state">No bonuses added. Click <strong>+ Add Bonus</strong> or choose <strong>3× Bonuses</strong> / <strong>4× Quarterly</strong> above.</div>';
    return;
  }

  state.bonuses.forEach((bonus, idx) => {
    const row = document.createElement('div');
    row.className = 'bonus-row';

    const labelInput = document.createElement('input');
    labelInput.type = 'text';
    labelInput.value = bonus.label;
    labelInput.placeholder = `Bonus #${idx + 1}`;
    labelInput.addEventListener('input', (e) => {
      bonus.label = e.target.value;
      renderResultsOnly();
    });

    const monthSelect = document.createElement('select');
    FISCAL_MONTHS.forEach((mName, mIdx) => {
      const opt = document.createElement('option');
      opt.value = String(mIdx);
      opt.textContent = mName;
      if (mIdx === bonus.monthIndex) opt.selected = true;
      monthSelect.appendChild(opt);
    });
    monthSelect.addEventListener('change', (e) => {
      bonus.monthIndex = Number(e.target.value);
      renderResultsOnly();
    });

    const amountInput = document.createElement('input');
    amountInput.type = 'number';
    amountInput.min = '0';
    amountInput.step = '1000';
    amountInput.value = String(bonus.amount);
    amountInput.addEventListener('input', (e) => {
      bonus.amount = Math.max(0, Number(e.target.value) || 0);
      renderResultsOnly();
    });

    const removeBtn = document.createElement('button');
    removeBtn.type = 'button';
    removeBtn.className = 'bonus-remove';
    removeBtn.title = 'Remove bonus';
    removeBtn.textContent = '×';
    removeBtn.addEventListener('click', () => {
      state.bonuses = state.bonuses.filter((b) => b.id !== bonus.id);
      renderAll();
    });

    row.append(labelInput, monthSelect, amountInput, removeBtn);
    bonusListEl.appendChild(row);
  });
}

function renderYearMetrics(container, data, config) {
  const surchargeLine =
    data.totalWithBonusTax.surcharge > 0
      ? `Includes ${formatPKR(data.totalWithBonusTax.surcharge)} surcharge (${(config.surcharge.rate * 100).toFixed(0)}%)`
      : config.surcharge?.enabled
      ? `9% surcharge applies above Rs. 10M`
      : 'No surcharge (withdrawn in Finance Act 2026)';

  container.innerHTML = `
    <div class="metric-box highlight">
      <span class="metric-label">Total Annual Tax (Salary + Bonuses)</span>
      <span class="metric-value">${formatPKR(data.totalWithBonusTax.totalTax)}</span>
      <span class="metric-sub">Effective rate: ${formatPct(data.totalWithBonusTax.effectiveRate)}</span>
    </div>
    <div class="metric-box">
      <span class="metric-label">Net Annual Take-Home</span>
      <span class="metric-value">${formatPKR(data.totalWithBonusTax.netIncome)}</span>
      <span class="metric-sub">Gross: ${formatPKR(data.grossAnnualIncome)}</span>
    </div>
    <div class="metric-box">
      <span class="metric-label">Base Monthly Salary Tax</span>
      <span class="metric-value">${formatPKR(data.monthlyBaseTax)}/mo</span>
      <span class="metric-sub">Salary-only tax: ${formatPKR(data.salaryOnlyTax.totalTax)}/yr</span>
    </div>
    <div class="metric-box">
      <span class="metric-label">Total Tax on Bonuses (${data.bonusCount})</span>
      <span class="metric-value">${formatPKR(data.totalBonusTax)}</span>
      <span class="metric-sub">Bonus effective rate: ${formatPct(data.bonusEffectiveRate)}</span>
    </div>
    <div class="metric-box" style="grid-column: 1 / -1;">
      <span class="metric-label">Applicable Slab &amp; Surcharge Status</span>
      <span class="metric-value">${data.totalWithBonusTax.slabLabel} (${(data.totalWithBonusTax.marginalRate * 100).toFixed(0)}% marginal)</span>
      <span class="metric-sub">${surchargeLine}</span>
    </div>
  `;
}

function renderTabContent(comparison) {
  const activeData = state.viewYear === 'recent' ? comparison.recent : comparison.previous;
  const activeConfig = state.viewYear === 'recent' ? state.recentConfig : state.previousConfig;

  if (state.activeTab === 'bonuses') {
    if (activeData.bonusBreakdown.length === 0) {
      tabContent.innerHTML =
        '<div class="empty-state">Add one or more bonuses on the left to see the exact marginal tax and net payout for each bonus.</div>';
      return;
    }

    const rows = activeData.bonusBreakdown
      .map(
        (b) => `
      <tr>
        <td><strong>${escapeHtml(b.label)}</strong></td>
        <td>${b.monthName}</td>
        <td>${formatPKR(b.amount)}</td>
        <td>${formatPKR(b.taxForThisBonus)}</td>
        <td><strong>${formatPKR(b.netBonus)}</strong></td>
        <td>${formatPct(b.effectiveBonusRate)}</td>
        <td>
          ${
            b.triggeredSlabJump
              ? `<span class="chip chip-jump">Slab Jump → ${(b.marginalRateAfter * 100).toFixed(0)}%</span>`
              : `<span class="chip chip-same">Same Slab (${(b.marginalRateAfter * 100).toFixed(0)}%)</span>`
          }
        </td>
      </tr>`
      )
      .join('');

    tabContent.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Bonus</th>
              <th>Month</th>
              <th>Gross Bonus</th>
              <th>Tax on Bonus</th>
              <th>Net Take-Home</th>
              <th>Effective Rate</th>
              <th>Slab Impact</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    `;
    return;
  }

  if (state.activeTab === 'schedule') {
    const rows = activeData.monthlySchedule
      .map(
        (m) => `
      <tr>
        <td><strong>${m.monthName}</strong></td>
        <td>${formatPKR(m.baseSalary)}</td>
        <td>${m.bonusPaid > 0 ? `${formatPKR(m.bonusPaid)} <span class="hint">(${escapeHtml(m.bonusLabels.join(', '))})</span>` : '—'}</td>
        <td>${formatPKR(m.totalMonthTax)}</td>
        <td><strong>${formatPKR(m.netMonthPay)}</strong></td>
      </tr>`
      )
      .join('');

    tabContent.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Fiscal Month</th>
              <th>Base Salary</th>
              <th>Bonus Paid</th>
              <th>Tax Withheld</th>
              <th>Net Pay</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    `;
    return;
  }

  // 'slabs'
  const currentSlabIdx = activeData.totalWithBonusTax.slabIndex;
  const rows = activeConfig.slabs
    .map(
      (s, i) => `
    <tr class="${i === currentSlabIdx ? 'active-slab' : ''}">
      <td>${i + 1}</td>
      <td>${escapeHtml(s.label)}</td>
      <td>${formatPKR(s.fixedTax)}</td>
      <td>${(s.rate * 100).toFixed(0)}%</td>
      <td>${i === currentSlabIdx ? '<span class="chip chip-jump">Your Bracket</span>' : '—'}</td>
    </tr>`
    )
    .join('');

  tabContent.innerHTML = `
    <p class="hint" style="margin-bottom: 10px;">${escapeHtml(activeConfig.notes || '')}</p>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>Annual Taxable Salary</th>
            <th>Fixed Tax</th>
            <th>Rate on Excess</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

function renderResultsOnly() {
  const activeBonuses = state.bonuses.filter((b) => b.amount > 0);
  const totalBonusAmount = activeBonuses.reduce((s, b) => s + b.amount, 0);
  bonusCountText.textContent = String(activeBonuses.length);
  totalBonusText.textContent = formatPKR(totalBonusAmount);

  annualBaseHint.textContent = `Annual Base Salary: ${formatPKR(state.monthlySalary * 12)}`;

  const comparison = compareFiscalYears(
    {
      monthlySalary: state.monthlySalary,
      exemptAllowances: state.exemptAllowances,
      bonuses: state.bonuses
    },
    state.recentConfig,
    state.previousConfig
  );

  const saved = comparison.differences.annualTaxSavedInRecent;
  if (saved > 0) {
    savingsBanner.classList.remove('neutral');
    savingsHeadline.textContent = `You save ${formatPKR(saved)}/year in ${state.recentConfig.id} compared to ${state.previousConfig.id}`;
    savingsMetric.textContent = `−${formatPKR(saved)} tax`;
  } else if (saved < 0) {
    savingsBanner.classList.add('neutral');
    savingsHeadline.textContent = `${state.recentConfig.id} tax is ${formatPKR(Math.abs(saved))}/year higher than ${state.previousConfig.id}`;
    savingsMetric.textContent = `+${formatPKR(Math.abs(saved))} tax`;
  } else {
    savingsBanner.classList.add('neutral');
    savingsHeadline.textContent = `Tax liability is identical between ${state.recentConfig.id} and ${state.previousConfig.id}`;
    savingsMetric.textContent = 'Rs. 0 diff';
  }

  recentYearTitle.textContent = state.recentConfig.label;
  recentYearMeta.textContent = `${state.recentConfig.taxYear} • ${state.recentConfig.financeAct}`;
  previousYearTitle.textContent = state.previousConfig.label;
  previousYearMeta.textContent = `${state.previousConfig.taxYear} • ${state.previousConfig.financeAct}`;

  budgetStatusBadge.textContent = `Active: ${state.recentConfig.financeAct} (${state.recentConfig.id})`;
  viewRecentBtn.textContent = state.recentConfig.label;
  viewPreviousBtn.textContent = state.previousConfig.label;

  renderYearMetrics(recentMetrics, comparison.recent, state.recentConfig);
  renderYearMetrics(previousMetrics, comparison.previous, state.previousConfig);
  renderTabContent(comparison);
}

function renderAll() {
  renderBonusList();
  renderResultsOnly();
}

function escapeHtml(str) {
  return String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

// Event Listeners
salaryInput.addEventListener('input', (e) => {
  const val = Math.max(0, Number(e.target.value) || 0);
  state.monthlySalary = state.salaryMode === 'monthly' ? val : Math.round(val / 12);
  renderResultsOnly();
});

exemptInput.addEventListener('input', (e) => {
  state.exemptAllowances = Math.max(0, Number(e.target.value) || 0);
  renderResultsOnly();
});

modeMonthlyBtn.addEventListener('click', () => {
  state.salaryMode = 'monthly';
  modeMonthlyBtn.classList.add('active');
  modeAnnualBtn.classList.remove('active');
  salaryLabel.textContent = 'Monthly Gross Salary (PKR)';
  salaryInput.value = String(state.monthlySalary);
  renderResultsOnly();
});

modeAnnualBtn.addEventListener('click', () => {
  state.salaryMode = 'annual';
  modeAnnualBtn.classList.add('active');
  modeMonthlyBtn.classList.remove('active');
  salaryLabel.textContent = 'Annual Base Salary (PKR)';
  salaryInput.value = String(state.monthlySalary * 12);
  renderResultsOnly();
});

document.querySelectorAll('.pill[data-salary]').forEach((btn) => {
  btn.addEventListener('click', () => {
    const monthly = Number(btn.dataset.salary);
    state.monthlySalary = monthly;
    salaryInput.value = String(state.salaryMode === 'monthly' ? monthly : monthly * 12);
    renderResultsOnly();
  });
});

document.getElementById('addBonusBtn').addEventListener('click', () => {
  state.bonuses.push({
    id: `b-${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
    label: `Bonus #${state.bonuses.length + 1}`,
    monthIndex: 11,
    amount: 100000
  });
  renderAll();
});

document.getElementById('preset3Btn').addEventListener('click', () => {
  const base = state.monthlySalary || 150000;
  state.bonuses = [
    { id: 'p3-1', label: 'Eid-ul-Fitr Bonus', monthIndex: 2, amount: base },
    { id: 'p3-2', label: 'Mid-Year Bonus', monthIndex: 5, amount: base },
    { id: 'p3-3', label: 'Annual Performance Bonus', monthIndex: 11, amount: Math.round(base * 1.5) }
  ];
  renderAll();
});

document.getElementById('preset4Btn').addEventListener('click', () => {
  const base = state.monthlySalary || 150000;
  state.bonuses = [
    { id: 'p4-1', label: 'Q1 Bonus', monthIndex: 2, amount: Math.round(base * 0.5) },
    { id: 'p4-2', label: 'Q2 / Eid Bonus', monthIndex: 5, amount: Math.round(base * 0.75) },
    { id: 'p4-3', label: 'Q3 Bonus', monthIndex: 8, amount: Math.round(base * 0.5) },
    { id: 'p4-4', label: 'Q4 Annual Bonus', monthIndex: 11, amount: base }
  ];
  renderAll();
});

document.getElementById('clearBonusBtn').addEventListener('click', () => {
  state.bonuses = [];
  renderAll();
});

document.querySelectorAll('.tab-btn[data-tab]').forEach((btn) => {
  btn.addEventListener('click', () => {
    state.activeTab = btn.dataset.tab;
    document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
    renderResultsOnly();
  });
});

viewRecentBtn.addEventListener('click', () => {
  state.viewYear = 'recent';
  viewRecentBtn.classList.add('active');
  viewPreviousBtn.classList.remove('active');
  renderResultsOnly();
});

viewPreviousBtn.addEventListener('click', () => {
  state.viewYear = 'previous';
  viewPreviousBtn.classList.add('active');
  viewRecentBtn.classList.remove('active');
  renderResultsOnly();
});

// June Budget Modal
function openBudgetModal() {
  budgetJsonError.classList.add('hidden');
  budgetJsonInput.value = JSON.stringify(state.recentConfig, null, 2);
  budgetModal.classList.remove('hidden');
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

function closeBudgetModal() {
  budgetModal.classList.add('hidden');
}

document.getElementById('openBudgetModalBtn').addEventListener('click', openBudgetModal);
document.getElementById('closeBudgetModalBtn').addEventListener('click', closeBudgetModal);
document.getElementById('cancelBudgetBtn').addEventListener('click', closeBudgetModal);

document.getElementById('resetOfficialBtn').addEventListener('click', () => {
  try { localStorage.removeItem(STORAGE_KEY); } catch {}
  state.recentConfig = structuredClone(OFFICIAL_FISCAL_YEARS[0]);
  budgetJsonInput.value = JSON.stringify(state.recentConfig, null, 2);
  budgetJsonError.classList.add('hidden');
  renderResultsOnly();
});

document.getElementById('loadSampleNextBudgetBtn').addEventListener('click', () => {
  const nextTemplate = structuredClone(state.recentConfig);
  nextTemplate.id = 'FY2027-28';
  nextTemplate.label = 'FY 2027–28 (June Budget)';
  nextTemplate.taxYear = 'Tax Year 2028';
  nextTemplate.financeAct = 'Finance Act 2027 (Custom)';
  nextTemplate.effectiveFrom = '2027-07-01';
  nextTemplate.effectiveTo = '2028-06-30';
  budgetJsonInput.value = JSON.stringify(nextTemplate, null, 2);
  budgetJsonError.classList.add('hidden');
});

document.getElementById('saveBudgetBtn').addEventListener('click', () => {
  try {
    const parsed = JSON.parse(budgetJsonInput.value);
    const check = validateBudgetConfig(parsed);
    if (!check.valid) {
      budgetJsonError.textContent = check.error;
      budgetJsonError.classList.remove('hidden');
      return;
    }
    state.recentConfig = parsed;
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(parsed)); } catch {}
    closeBudgetModal();
    renderResultsOnly();
  } catch (err) {
    budgetJsonError.textContent = `Invalid JSON: ${err.message}`;
    budgetJsonError.classList.remove('hidden');
  }
});

// Initial render
renderAll();
