# SHAmory, Inc. — Manager.io monthly close (code session brief)

You are helping Scott close the books for SHAmory, Inc. (small S corp: children's bitcoin books + merch) in **Manager.io desktop edition** (v26.8.x) running on this Mac. The playbook is `Manager-Monthly-Close-Procedure.md` in this folder — **read it first and follow it**; it encodes the rules learned in the July and August 2026 closes.

## Goal
Automate the mechanical part of each monthly close through Manager's local API: prepare statement data, post routine entries, and reconcile. Scott makes the judgment calls; you flag anything not covered by the procedure doc instead of guessing.

## Ground rules
1. **Read-only until approved.** First get API access working with read-only calls (list bank accounts, read balances). Post nothing until Scott says so.
2. **Plan, then post.** For each month, produce a plan file (`plan-YYYY-MM.md` / `.csv`) listing every entry to create, edit, or delete — date, type, accounts, amounts, description, source. Scott approves the plan; then post it.
3. **Dry-run first.** Every posting script has a `--dry-run` mode that prints exactly what it would send.
4. **Never delete without listing it first** and getting a yes. Prefer creating entries directly from statement data over importing-then-deleting (e.g. create one Inter Account Transfer instead of importing both halves).
5. **Back up before posting** (Manager → Backup, Timestamp + Attachments, cloud folder) and again at the end.
6. Keep 7/31/2026 balances untouched — they are tied out to QuickBooks. Corrections go in the current month.
7. Keep credentials (the access token) out of files committed anywhere; use an environment variable.

## First-time setup
1. Scott creates a token: Manager → Settings → **Access Tokens** → New Access Token. (The page also has an **API** link — open it for the endpoint docs/base URL.)
2. Find the local base URL the desktop app serves (check the API link, or the app's local port). Confirm with one read-only call that lists Bank and Cash Accounts; compare to the 8/31 balances below.
3. If the API is not reachable from the terminal, stop and tell Scott — fallback is that you prep files and plans, and entries are made by hand or by Claude clicking through the app.

## Accounts
Bank and Cash Accounts (credit cards are set up here; balances owed show negative):

| Code | Name | 8/31/2026 balance |
|---|---|---:|
| 1005 | Cash - BlueVine Checking #4526 | 2,679.10 |
| 1020 | Bitcoin (Onchain) - Ledger Sales | 18,368.27 |
| 1040 | Bitcoin (Onchain) - Misc Payments | 19,258.24 |
| 1050 | Bitcoin (Lightning/Onchain) - OpenNode | 1,484.44 |
| 1055 | Bitcoin - OpenNode Transfers | 23,108.16 |
| 1060 | Bitcoin (Lightning) - BlueWallet/Muun/WOS/Speed | 85.46 |
| 1065 | Bitcoin - Lightning Transfers | 60,568.21 |
| 1090 | Strike Bank | 8.80 |
| 2007 | Accrued Expenses - AmEx #4 #201002 | (5,002.49) |
| 2012 | Accrued Expenses - Chase Ink Bus Cash #6879 | 0.00 |
| 2015 | Accrued Expense - US Bank #3 #0312 | (9,183.68) |
| 2020 | Accrued Expenses - BofA 1 #3044 | (30,790.94) |
| 2025 | Accrued Expense - BofA Sweep 1 #5787 | 30,713.40 |
| 2040 | Accrued Expense - US Bank #3188 | (12,201.98) |
| 2060 | Accrued Expense - US Bank #2 #7398 | (2,890.06) |
| 2070 / 2075 | BofA #2 / BofA Sweep 2 (Closed) | (9,571.42) / 9,571.42 |
| | **Total** | **96,204.93** |

Chart of accounts used in the close: 1105 AR - Deposit in Transit - Clearing (8/31: 277.30) · 2200 Sales tax to pay (8/31: 13.17 = CA tax due) · 2305 Loan from Shareholder - Scott & Mallory Sibley (9,999.00) · 2310 Long-term business loans (1,892.32) · 4000 Website · 4010 Conference · 4020 In-person · 4030 Bulk · 4040 Other · 4050 Amazon · 4080 Website Shipping · 4090 Other Shipping · 5000/5010/5020/5030/5050/5070/5080 COGS · 6183 Software & apps · 6205 Credit Card & Loan Interest Paid · 6230 Memberships · 6240 Merchant account fees · 6300 Federal/State Tax/Filing Fees · 6363 Travel - Hotels · 6500 Inventory Damage · 8000 Bitcoin Gain or Loss (Unrealized/Non-taxable) · Interest Earned.

Inventory items include BK-GNB Goodnight Bitcoin Book and BK-MON If You Give a Monster a Bitcoin Book (14 items total; 8/31 inventory on hand 17,771.55).

## September 2026 — known items (from the August close)
- 9/18 BlueVine "SHAMORY, TRANSFER" +277.30 → Receipt to **1105** (clears August Stripe receivable)
- 9/1 BlueVine "Interest earned in August 2026" +2.01 → Interest Earned
- 9/8 AmEx LOC payment 247.84 → split Payment: 233.34 to 2310 / 14.50 to 6205. 2310 should end September at **1,658.98**
- BlueVine → card payments to pair as transfers: 9/2 US Bank 350.00 and 32.00, 9/21 US Bank 93.00, 9/21 BofA 47.99, 9/23 BofA 35.79, 9/23 AmEx 51.00 (identify each destination from the card files; use the BlueVine date)
- US Bank 0312 (2015): $1.00 minimum interest fee in the 8/15–9/14 cycle
- BofA 5787 CSV: drop card 3044 rows (3044 comes from its own .qbo); flip signs
- Month-end: sales JE from Scott's sales schedule, bitcoin revaluation per wallet (Receipts/Payments to 8000), COGS write-off from units sold, then Step 9 verification and backup

## Folder layout
```
SHAmory-Close/                  ← start the session here
├── CLAUDE.md                   ← this brief
├── Manager-Monthly-Close-Procedure.md
├── scripts/                    ← reusable code (you write these; reused every month)
└── months/
    ├── 2026-09/
    │   ├── raw/                ← Scott drops the month's downloads here, untouched
    │   ├── prepped/            ← your cleaned files (never overwrite raw/)
    │   ├── plan-2026-09.md     ← entries to post, for Scott's approval
    │   └── close-2026-09.md    ← what was posted + Step 9 results
    └── 2026-10/ …
```
Work only inside the month folder Scott names. Scripts take the month as an argument (e.g. `--month 2026-09`) and never hard-code a month.

## Files Scott will provide each month (in `months/YYYY-MM/raw/`)
Statement downloads (BlueVine CSV, BofA 5787 CSV, BofA 3044 .qbo, US Bank 3188/0312/7398 .qfx, AmEx .qfx, Chase), PDF statements incl. AmEx LOC, sales schedule, BTC balances + month-end price, units sold by SKU and channel.
