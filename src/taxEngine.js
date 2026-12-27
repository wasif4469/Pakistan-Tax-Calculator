import { FISCAL_MONTHS } from './data/fbrSlabs.js';

/**
 * Computes annual income tax (base slab tax + optional surcharge) for a given taxable income.
 * @param {number} rawIncome - Annual taxable income in PKR.
 * @param {object} fiscalConfig - Fiscal year slab and surcharge configuration.
 */
export function calculateAnnualTax(rawIncome, fiscalConfig) {
  const income = Math.max(0, Number(rawIncome) || 0);
  const slabs = fiscalConfig?.slabs ?? [];

  if (slabs.length === 0) {
    throw new Error('Fiscal year configuration must include at least one tax slab.');
  }

  let matchedIndex = 0;
  let matchedSlab = slabs[0];

  for (let i = 0; i < slabs.length; i += 1) {
    const slab = slabs[i];
    const withinUpper = slab.max === null || income <= slab.max;
    if (income > slab.min && withinUpper) {
      matchedIndex = i;
      matchedSlab = slab;
      break;
    }
    if (income === 0 && slab.min === 0) {
      matchedIndex = 0;
      matchedSlab = slab;
      break;
    }
  }

  const taxableExcess = Math.max(0, income - matchedSlab.min);
  const baseTax = Math.round(matchedSlab.fixedTax + taxableExcess * matchedSlab.rate);

  const surchargeCfg = fiscalConfig.surcharge;
  let surcharge = 0;
  if (surchargeCfg?.enabled && income > surchargeCfg.threshold) {
    surcharge = Math.round(baseTax * surchargeCfg.rate);
  }

  const totalTax = baseTax + surcharge;
  const effectiveRate = income > 0 ? totalTax / income : 0;

  return {
    taxableIncome: income,
    baseTax,
    surcharge,
    totalTax,
    netIncome: Math.max(0, income - totalTax),
    effectiveRate,
    marginalRate: matchedSlab.rate,
    slabIndex: matchedIndex,
    slabLabel: matchedSlab.label
  };
}

/**
 * Calculates salary tax, cumulative bonus tax impact, individual bonus breakdown,
 * and a 12-month fiscal year (July–June) payroll withholding schedule.
 */
export function calculateSalaryAndBonuses(input, fiscalConfig) {
  const monthlySalary = Math.max(0, Number(input.monthlySalary) || 0);
  const exemptAllowances = Math.max(0, Number(input.exemptAllowances) || 0);
  const rawBonuses = Array.isArray(input.bonuses) ? input.bonuses : [];

  const annualBaseSalary = monthlySalary * 12;
  const cleanBonuses = rawBonuses
    .map((b, idx) => ({
      id: b.id ?? `bonus-${idx + 1}`,
      label: (b.label || `Bonus #${idx + 1}`).trim(),
      monthIndex: Number.isInteger(b.monthIndex) ? Math.min(11, Math.max(0, b.monthIndex)) : 11,
      amount: Math.max(0, Number(b.amount) || 0)
    }))
    .filter((b) => b.amount > 0);

  const totalBonuses = cleanBonuses.reduce((sum, b) => sum + b.amount, 0);
  const grossAnnualIncome = annualBaseSalary + totalBonuses;

  const taxableSalaryOnly = Math.max(0, annualBaseSalary - exemptAllowances);
  const taxableTotalIncome = Math.max(0, grossAnnualIncome - exemptAllowances);

  const salaryOnlyTax = calculateAnnualTax(taxableSalaryOnly, fiscalConfig);
  const totalWithBonusTax = calculateAnnualTax(taxableTotalIncome, fiscalConfig);

  const totalBonusTax = Math.max(0, totalWithBonusTax.totalTax - salaryOnlyTax.totalTax);
  const bonusEffectiveRate = totalBonuses > 0 ? totalBonusTax / totalBonuses : 0;

  // Sort bonuses in fiscal year order (July = 0 .. June = 11) so cumulative slab jumps are accurate
  const sortedBonuses = [...cleanBonuses].sort((a, b) => a.monthIndex - b.monthIndex);

  let runningBonusSum = 0;
  let prevTaxResult = salaryOnlyTax;

  const bonusBreakdown = sortedBonuses.map((bonus) => {
    const cumulativeBefore = taxableSalaryOnly + runningBonusSum;
    runningBonusSum += bonus.amount;
    const cumulativeAfter = taxableSalaryOnly + runningBonusSum;
    const nextTaxResult = calculateAnnualTax(cumulativeAfter, fiscalConfig);

    const taxForThisBonus = Math.max(0, nextTaxResult.totalTax - prevTaxResult.totalTax);
    const netBonus = Math.max(0, bonus.amount - taxForThisBonus);
    const triggeredSlabJump = nextTaxResult.slabIndex > prevTaxResult.slabIndex;

    const item = {
      ...bonus,
      monthName: FISCAL_MONTHS[bonus.monthIndex],
      cumulativeIncomeBefore: cumulativeBefore,
      cumulativeIncomeAfter: cumulativeAfter,
      taxForThisBonus,
      netBonus,
      effectiveBonusRate: bonus.amount > 0 ? taxForThisBonus / bonus.amount : 0,
      triggeredSlabJump,
      slabBefore: prevTaxResult.slabLabel,
      slabAfter: nextTaxResult.slabLabel,
      marginalRateAfter: nextTaxResult.marginalRate
    };

    prevTaxResult = nextTaxResult;
    return item;
  });

  // 12-month payroll schedule (base salary taxed evenly at salaryOnlyTax / 12,
  // plus marginal tax withheld in the month each bonus is paid)
  const baseMonthlyTax = salaryOnlyTax.totalTax / 12;
  const monthlySchedule = FISCAL_MONTHS.map((monthName, monthIndex) => {
    const monthBonuses = bonusBreakdown.filter((b) => b.monthIndex === monthIndex);
    const bonusPaid = monthBonuses.reduce((s, b) => s + b.amount, 0);
    const bonusTax = monthBonuses.reduce((s, b) => s + b.taxForThisBonus, 0);
    const totalMonthTax = Math.round(baseMonthlyTax + bonusTax);
    const grossMonthPay = monthlySalary + bonusPaid;
    const netMonthPay = Math.max(0, grossMonthPay - totalMonthTax);

    return {
      monthIndex,
      monthName,
      baseSalary: monthlySalary,
      bonusPaid,
      bonusLabels: monthBonuses.map((b) => b.label),
      baseTaxWithheld: Math.round(baseMonthlyTax),
      bonusTaxWithheld: bonusTax,
      totalMonthTax,
      grossMonthPay,
      netMonthPay
    };
  });

  return {
    fiscalYearId: fiscalConfig.id,
    fiscalYearLabel: fiscalConfig.label,
    annualBaseSalary,
    monthlySalary,
    exemptAllowances,
    totalBonuses,
    bonusCount: cleanBonuses.length,
    grossAnnualIncome,
    taxableSalaryOnly,
    taxableTotalIncome,
    salaryOnlyTax,
    totalWithBonusTax,
    totalBonusTax,
    netTotalBonuses: Math.max(0, totalBonuses - totalBonusTax),
    bonusEffectiveRate,
    monthlyBaseTax: Math.round(baseMonthlyTax),
    monthlyBaseNet: Math.max(0, monthlySalary - Math.round(baseMonthlyTax)),
    bonusBreakdown,
    monthlySchedule
  };
}

/**
 * Compares recent fiscal year against previous fiscal year for the same income & bonus profile.
 */
export function compareFiscalYears(input, recentConfig, previousConfig) {
  const recent = calculateSalaryAndBonuses(input, recentConfig);
  const previous = calculateSalaryAndBonuses(input, previousConfig);

  return {
    recent,
    previous,
    differences: {
      annualTaxSavedInRecent: previous.totalWithBonusTax.totalTax - recent.totalWithBonusTax.totalTax,
      salaryOnlyTaxSavedInRecent: previous.salaryOnlyTax.totalTax - recent.salaryOnlyTax.totalTax,
      bonusTaxSavedInRecent: previous.totalBonusTax - recent.totalBonusTax,
      monthlyBaseTaxSavedInRecent: previous.monthlyBaseTax - recent.monthlyBaseTax,
      netTakeHomeGainInRecent: recent.totalWithBonusTax.netIncome - previous.totalWithBonusTax.netIncome
    }
  };
}

/**
 * Validates a custom or June-budget-updated fiscal year slab configuration.
 */
export function validateBudgetConfig(config) {
  if (!config || typeof config !== 'object') {
    return { valid: false, error: 'Configuration must be a JSON object.' };
  }
  if (!config.id || !config.label) {
    return { valid: false, error: 'Configuration must include "id" and "label".' };
  }
  if (!Array.isArray(config.slabs) || config.slabs.length === 0) {
    return { valid: false, error: 'Configuration must include a non-empty "slabs" array.' };
  }

  for (let i = 0; i < config.slabs.length; i += 1) {
    const slab = config.slabs[i];
    if (typeof slab.min !== 'number' || slab.min < 0) {
      return { valid: false, error: `Slab ${i + 1}: "min" must be a non-negative number.` };
    }
    if (slab.max !== null && (typeof slab.max !== 'number' || slab.max <= slab.min)) {
      return { valid: false, error: `Slab ${i + 1}: "max" must be null or greater than "min".` };
    }
    if (typeof slab.rate !== 'number' || slab.rate < 0 || slab.rate > 1) {
      return { valid: false, error: `Slab ${i + 1}: "rate" must be a decimal between 0 and 1 (e.g. 0.20 for 20%).` };
    }
    if (typeof slab.fixedTax !== 'number' || slab.fixedTax < 0) {
      return { valid: false, error: `Slab ${i + 1}: "fixedTax" must be a non-negative number.` };
    }
  }

  return { valid: true, error: null };
}
