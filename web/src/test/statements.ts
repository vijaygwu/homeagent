// The four statements of one made-up association, as the server answers
// them: what the test of the Statements page and the test of the shared
// tables of `statementTables.tsx` both draw from
// (docs/specs/u6-money-pages.md, U6-12 and U6-15). They stood in
// `web/src/pages/Statements.test.tsx` and moved here unchanged, with what
// they are made of, so that the page's own tables and the tables a board
// packet is drawn with are held to the same answers.
import type { components } from "../api/schema";

export type Period = components["schemas"]["PeriodOut"];
export type BalanceSheetData = components["schemas"]["BalanceSheetOut"];
export type IncomeStatementData = components["schemas"]["IncomeStatementOut"];
export type IncomeFigures = components["schemas"]["IncomeFiguresOut"];
export type ReceivablesData = components["schemas"]["ReceivablesAgingOut"];
export type PayablesData = components["schemas"]["PayablesAgingOut"];

export const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
export const ASSOCIATION = { id: ASSOCIATION_ID, name: "Abbott Townhomes" };

export function period(label: string, closed: boolean): Period {
  return {
    label,
    first_day: `${label}-01`,
    last_day: `${label}-28`,
    status: closed ? "closed" : "open",
    closed_at: closed ? "2026-12-01T17:03:11.482913Z" : null,
  };
}

export const FISCAL_YEAR = { first_month: "2025-01", last_month: "2025-12" };

// A balance sheet in balance, unless a test names another total of
// liabilities and fund balance for the operating fund. The operating fund
// has a prepaid account at zero; the reserve fund has no cash, results of
// earlier years, a loss for the year and a fund balance below zero.
export function balanceSheet(
  label = "2025-02",
  operatingLiabilitiesAndFundBalance = 15850000,
): BalanceSheetData {
  return {
    association: ASSOCIATION,
    period: period(label, label !== "2025-03"),
    fiscal_year: FISCAL_YEAR,
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        assets: [
          { code: "1000", name: "Operating cash", amount_cents: 13850000 },
          {
            code: "1200",
            name: "Assessments receivable",
            amount_cents: 2000000,
          },
        ],
        total_assets_cents: 15850000,
        liabilities: [
          { code: "2000", name: "Accounts payable", amount_cents: 520000 },
          { code: "2100", name: "Prepaid assessments", amount_cents: 0 },
          {
            code: "2900",
            name: "Due to (from) reserve fund",
            amount_cents: 1200000,
          },
        ],
        total_liabilities_cents: 1720000,
        fund_balance: {
          accounts: [
            {
              code: "3000",
              name: "Operating fund balance",
              amount_cents: 10000000,
            },
          ],
          prior_years_net_cents: 0,
          net_income_ytd_cents: 4130000,
          end_cents: 14130000,
        },
        total_liabilities_and_fund_balance_cents:
          operatingLiabilitiesAndFundBalance,
      },
      {
        code: "reserve",
        name: "Reserve fund",
        assets: [
          { code: "1500", name: "Reserve cash", amount_cents: 0 },
          {
            code: "1900",
            name: "Due from (to) operating fund",
            amount_cents: 1200000,
          },
        ],
        total_assets_cents: 1200000,
        liabilities: [
          {
            code: "2500",
            name: "Accounts payable, reserve",
            amount_cents: 1450000,
          },
        ],
        total_liabilities_cents: 1450000,
        fund_balance: {
          accounts: [
            {
              code: "3500",
              name: "Replacement fund balance",
              amount_cents: 0,
            },
          ],
          prior_years_net_cents: 100000,
          net_income_ytd_cents: -350000,
          end_cents: -250000,
        },
        total_liabilities_and_fund_balance_cents: 1200000,
      },
    ],
  };
}

export function figures(
  monthActual: number,
  monthBudget: number,
  ytdActual: number,
  ytdBudget: number,
  annualBudget: number,
): IncomeFigures {
  return {
    month_actual_cents: monthActual,
    month_budget_cents: monthBudget,
    ytd_actual_cents: ytdActual,
    ytd_budget_cents: ytdBudget,
    annual_budget_cents: annualBudget,
  };
}

// An income statement against a budget. Assessments are under budget for
// the month and over it for the year; landscaping has no actual in the
// month; the pool has a negative actual and no budget; the reserve fund is
// exactly on budget and has no expense account.
export function incomeStatement(): IncomeStatementData {
  const assessments = figures(2400000, 2500000, 4800000, 4700000, 30000000);
  const reserve = figures(600000, 600000, 1200000, 1200000, 7200000);
  return {
    association: ASSOCIATION,
    period: period("2025-02", true),
    fiscal_year: FISCAL_YEAR,
    budget: { first_month: "2025-01", adopted_on: "2025-01-01" },
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        revenue_accounts: [
          { code: "4000", name: "Assessments", ...assessments },
        ],
        expense_accounts: [
          {
            code: "6100",
            name: "Landscaping",
            ...figures(0, 400000, 400000, 800000, 4800000),
          },
          { code: "6110", name: "Pool", ...figures(-90000, 0, 0, 0, 0) },
        ],
        revenue: assessments,
        expenses: figures(-90000, 400000, 400000, 800000, 4800000),
        net: figures(2490000, 2100000, 4400000, 3900000, 25200000),
      },
      {
        code: "reserve",
        name: "Reserve fund",
        revenue_accounts: [
          { code: "4500", name: "Reserve assessments", ...reserve },
        ],
        expense_accounts: [],
        revenue: reserve,
        expenses: figures(0, 0, 0, 0, 0),
        net: reserve,
      },
    ],
  };
}

/** The same statement as the server sends it when no budget was adopted:
 * `budget` is null and every budget figure is zero. */
export function withoutBudget(data: IncomeStatementData): IncomeStatementData {
  const unplanned = <Row extends IncomeFigures>(row: Row): Row => ({
    ...row,
    month_budget_cents: 0,
    ytd_budget_cents: 0,
    annual_budget_cents: 0,
  });
  return {
    ...data,
    budget: null,
    funds: data.funds.map((fund) => ({
      ...fund,
      revenue_accounts: fund.revenue_accounts.map(unplanned),
      expense_accounts: fund.expense_accounts.map(unplanned),
      revenue: unplanned(fund.revenue),
      expenses: unplanned(fund.expenses),
      net: unplanned(fund.net),
    })),
  };
}

// Three units: one owes a month, one owes in each of the three older
// columns, and one is in credit.
export function receivables(): ReceivablesData {
  const aged = (
    label: string,
    ages: [number, number, number, number],
    prepaid: number,
  ) => ({
    unit: { id: `01960000-0000-7000-8000-000000000${label}`, label },
    days_0_30_cents: ages[0],
    days_31_60_cents: ages[1],
    days_61_90_cents: ages[2],
    days_over_90_cents: ages[3],
    owed_cents: ages[0] + ages[1] + ages[2] + ages[3],
    prepaid_cents: prepaid,
  });
  return {
    association: ASSOCIATION,
    period: period("2025-02", true),
    items: [
      aged("101", [34700, 0, 0, 0], 0),
      aged("102", [0, 10000, 20000, 30000], 0),
      aged("103", [0, 0, 0, 0], 50000),
    ],
    totals: {
      days_0_30_cents: 34700,
      days_31_60_cents: 10000,
      days_61_90_cents: 20000,
      days_over_90_cents: 30000,
      owed_cents: 94700,
      prepaid_cents: 50000,
    },
    units_owing: 2,
    units_in_credit: 1,
    receivable_account_cents: 94700,
    prepaid_account_cents: 50000,
  };
}

// The operating fund owes one vendor in two columns; the reserve fund owes
// nothing, and its payable account is zero unless a test names a balance.
export function payables(reservePayableCents = 0): PayablesData {
  return {
    association: ASSOCIATION,
    period: period("2025-02", true),
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        items: [
          {
            vendor: {
              id: "01960000-0000-7000-8000-0000000000b1",
              name: "Acme Plumbing",
            },
            days_0_30_cents: 120000,
            days_31_60_cents: 400000,
            days_61_90_cents: 0,
            days_over_90_cents: 0,
            owed_cents: 520000,
          },
        ],
        totals: {
          days_0_30_cents: 120000,
          days_31_60_cents: 400000,
          days_61_90_cents: 0,
          days_over_90_cents: 0,
          owed_cents: 520000,
        },
        payable_account_cents: 520000,
      },
      {
        code: "reserve",
        name: "Reserve fund",
        items: [],
        totals: {
          days_0_30_cents: 0,
          days_31_60_cents: 0,
          days_61_90_cents: 0,
          days_over_90_cents: 0,
          owed_cents: 0,
        },
        payable_account_cents: reservePayableCents,
      },
    ],
  };
}
