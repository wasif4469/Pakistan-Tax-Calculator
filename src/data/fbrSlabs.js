export const OFFICIAL_FISCAL_YEARS = [
  {
    id: 'FY2026-27',
    label: 'FY 2026–27 (Recent)',
    taxYear: 'Tax Year 2027',
    financeAct: 'Finance Act 2026',
    effectiveFrom: '2026-07-01',
    effectiveTo: '2027-06-30',
    salariedThresholdPercent: 75,
    isRecent: true,
    notes:
      'Finance Act 2026 lowered mid-tier rates (23% → 20%, 30% → 25%), expanded the 35% top bracket threshold from Rs. 4.1M to Rs. 7.0M, and withdrew the 9% surcharge above Rs. 10M.',
    surcharge: {
      enabled: false,
      threshold: 10000000,
      rate: 0
    },
    slabs: [
      { min: 0, max: 600000, fixedTax: 0, rate: 0, label: 'Up to Rs. 600,000' },
      { min: 600000, max: 1200000, fixedTax: 0, rate: 0.01, label: 'Rs. 600,001 – Rs. 1,200,000' },
      { min: 1200000, max: 2200000, fixedTax: 6000, rate: 0.11, label: 'Rs. 1,200,001 – Rs. 2,200,000' },
      { min: 2200000, max: 3200000, fixedTax: 116000, rate: 0.20, label: 'Rs. 2,200,001 – Rs. 3,200,000' },
      { min: 3200000, max: 4100000, fixedTax: 316000, rate: 0.25, label: 'Rs. 3,200,001 – Rs. 4,100,000' },
      { min: 4100000, max: 5600000, fixedTax: 541000, rate: 0.29, label: 'Rs. 4,100,001 – Rs. 5,600,000' },
      { min: 5600000, max: 7000000, fixedTax: 976000, rate: 0.32, label: 'Rs. 5,600,001 – Rs. 7,000,000' },
      { min: 7000000, max: null, fixedTax: 1424000, rate: 0.35, label: 'Above Rs. 7,000,000' }
    ]
  },
  {
    id: 'FY2025-26',
    label: 'FY 2025–26 (Previous)',
    taxYear: 'Tax Year 2026',
    financeAct: 'Finance Act 2025',
    effectiveFrom: '2025-07-01',
    effectiveTo: '2026-06-30',
    salariedThresholdPercent: 50,
    isRecent: false,
    notes:
      'Finance Act 2025 reduced the 1M–1.2M slab to 1%, set 23% and 30% intermediate slabs, and applied a 9% surcharge on income tax when annual taxable income exceeds Rs. 10,000,000.',
    surcharge: {
      enabled: true,
      threshold: 10000000,
      rate: 0.09
    },
    slabs: [
      { min: 0, max: 600000, fixedTax: 0, rate: 0, label: 'Up to Rs. 600,000' },
      { min: 600000, max: 1200000, fixedTax: 0, rate: 0.01, label: 'Rs. 600,001 – Rs. 1,200,000' },
      { min: 1200000, max: 2200000, fixedTax: 6000, rate: 0.11, label: 'Rs. 1,200,001 – Rs. 2,200,000' },
      { min: 2200000, max: 3200000, fixedTax: 116000, rate: 0.23, label: 'Rs. 2,200,001 – Rs. 3,200,000' },
      { min: 3200000, max: 4100000, fixedTax: 346000, rate: 0.30, label: 'Rs. 3,200,001 – Rs. 4,100,000' },
      { min: 4100000, max: null, fixedTax: 616000, rate: 0.35, label: 'Above Rs. 4,100,000' }
    ]
  }
];

export const FISCAL_MONTHS = [
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
  'January',
  'February',
  'March',
  'April',
  'May',
  'June'
];
