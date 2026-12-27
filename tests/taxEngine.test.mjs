import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { OFFICIAL_FISCAL_YEARS } from '../src/data/fbrSlabs.js';
import {
  calculateAnnualTax,
  calculateSalaryAndBonuses,
  compareFiscalYears,
  validateBudgetConfig
} from '../src/taxEngine.js';

const fy2627 = OFFICIAL_FISCAL_YEARS.find((y) => y.id === 'FY2026-27');
const fy2526 = OFFICIAL_FISCAL_YEARS.find((y) => y.id === 'FY2025-26');

test('FY 2026-27 (Finance Act 2026) slabs calculate exact official tax', () => {
  assert.equal(calculateAnnualTax(600000, fy2627).totalTax, 0);
  assert.equal(calculateAnnualTax(1200000, fy2627).totalTax, 6000);
  assert.equal(calculateAnnualTax(2200000, fy2627).totalTax, 116000);
  assert.equal(calculateAnnualTax(3200000, fy2627).totalTax, 316000);
  assert.equal(calculateAnnualTax(4100000, fy2627).totalTax, 541000);
  assert.equal(calculateAnnualTax(5600000, fy2627).totalTax, 976000);
  assert.equal(calculateAnnualTax(7000000, fy2627).totalTax, 1424000);

  // Above 7M: 1,424,000 + 35% of excess, no 9% surcharge
  const highEarner = calculateAnnualTax(12000000, fy2627);
  assert.equal(highEarner.baseTax, 1424000 + Math.round(5000000 * 0.35)); // 3,174,000
  assert.equal(highEarner.surcharge, 0);
  assert.equal(highEarner.totalTax, 3174000);
});

test('FY 2025-26 (Finance Act 2025) slabs and 9% surcharge above 10M', () => {
  assert.equal(calculateAnnualTax(600000, fy2526).totalTax, 0);
  assert.equal(calculateAnnualTax(1200000, fy2526).totalTax, 6000);
  assert.equal(calculateAnnualTax(2200000, fy2526).totalTax, 116000);
  assert.equal(calculateAnnualTax(3200000, fy2526).totalTax, 346000);
  assert.equal(calculateAnnualTax(4100000, fy2526).totalTax, 616000);

  // Exactly 10M: no surcharge yet
  const at10M = calculateAnnualTax(10000000, fy2526);
  assert.equal(at10M.baseTax, 616000 + Math.round(5900000 * 0.35)); // 2,681,000
  assert.equal(at10M.surcharge, 0);

  // 12M: 9% surcharge applies on baseTax
  const at12M = calculateAnnualTax(12000000, fy2526);
  const expectedBase = 616000 + Math.round(5900000 * 0.35 + 2000000 * 0.35); // 3,381,000
  assert.equal(at12M.baseTax, expectedBase);
  assert.equal(at12M.surcharge, Math.round(expectedBase * 0.09));
  assert.equal(at12M.totalTax, expectedBase + Math.round(expectedBase * 0.09));
});

test('Multi-bonus calculation (4 bonuses a year) reconciles exactly with total annual tax', () => {
  const input = {
    monthlySalary: 250000, // 3,000,000 annual base
    exemptAllowances: 0,
    bonuses: [
      { id: 'b1', label: 'Q1 Bonus', monthIndex: 2, amount: 150000 }, // Sep (3.15M)
      { id: 'b2', label: 'Eid Bonus', monthIndex: 5, amount: 200000 }, // Dec (3.35M -> jumps 20% -> 25% slab!)
      { id: 'b3', label: 'Q3 Bonus', monthIndex: 8, amount: 150000 }, // Mar (3.50M)
      { id: 'b4', label: 'Annual Bonus', monthIndex: 11, amount: 400000 } // Jun (3.90M)
    ]
  };

  const result = calculateSalaryAndBonuses(input, fy2627);

  assert.equal(result.annualBaseSalary, 3000000);
  assert.equal(result.totalBonuses, 900000);
  assert.equal(result.grossAnnualIncome, 3900000);

  const sumIndividualBonusTax = result.bonusBreakdown.reduce((s, b) => s + b.taxForThisBonus, 0);
  assert.equal(sumIndividualBonusTax, result.totalBonusTax);
  assert.equal(result.salaryOnlyTax.totalTax + result.totalBonusTax, result.totalWithBonusTax.totalTax);

  // Eid Bonus pushed cumulative income from 3,150,000 to 3,350,000 (crossing 3,200,000 threshold)
  assert.equal(result.bonusBreakdown[1].triggeredSlabJump, true);
  assert.equal(result.monthlySchedule.length, 12);
});

test('Year-over-year comparison shows exact tax savings in FY 2026-27 vs FY 2025-26', () => {
  const input = {
    monthlySalary: 300000, // 3.6M base
    exemptAllowances: 0,
    bonuses: [
      { id: 'b1', label: 'Bonus 1', monthIndex: 2, amount: 200000 },
      { id: 'b2', label: 'Bonus 2', monthIndex: 6, amount: 200000 },
      { id: 'b3', label: 'Bonus 3', monthIndex: 11, amount: 200000 }
    ]
  };

  const comparison = compareFiscalYears(input, fy2627, fy2526);
  // Total income = 4.2M
  // FY 2026-27: 541,000 + 29% of 100,000 = 570,000
  // FY 2025-26: 616,000 + 35% of 100,000 = 651,000
  assert.equal(comparison.recent.totalWithBonusTax.totalTax, 570000);
  assert.equal(comparison.previous.totalWithBonusTax.totalTax, 651000);
  assert.equal(comparison.differences.annualTaxSavedInRecent, 81000);
});

test('Budget config validator rejects invalid slabs and accepts valid June budget JSON', () => {
  assert.equal(validateBudgetConfig(fy2627).valid, true);
  assert.equal(validateBudgetConfig({ id: 'x', label: 'y', slabs: [] }).valid, false);
  assert.equal(
    validateBudgetConfig({
      id: 'FY2027-28',
      label: 'FY 2027-28 (Custom)',
      slabs: [{ min: 0, max: 600000, fixedTax: 0, rate: 1.5 }]
    }).valid,
    false
  );
});

test('Shared fbrSlabs.json stays in sync with fbrSlabs.js for Streamlit and Web App', () => {
  const jsonSlabs = JSON.parse(
    fs.readFileSync(new URL('../src/data/fbrSlabs.json', import.meta.url), 'utf-8')
  );
  assert.deepEqual(jsonSlabs, OFFICIAL_FISCAL_YEARS);
});
