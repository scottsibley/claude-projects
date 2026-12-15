# SHAmory, Inc. — Monthly Close in Manager.io

**Established during the July 2026 parallel run and updated after the August, September, October and November 2026 closes. Every step below reflects something that actually came up — the order and the warnings exist for a reason.**

---

## Posting through the API (from September 2026)

Since September 2026 the close is posted through Manager's local API (`http://127.0.0.1:55667/api2`, token in `MANAGER_API_KEY`) instead of by importing files. Scripts live in `scripts/`; each takes `--month YYYY-MM`.

1. **Prep** — `prep_statements.py` normalizes `raw/` into `prepped/` (one CSV per account, `all-transactions.csv`, `summary.csv` with opening, activity, closing and file balance). Tie each closing balance to the statement, rolling forward as in Step 9.
2. **Check opening balances** — `check_balances.py` compares Manager to `opening-balances.csv` (prior month-end).
3. **Plan** — write `plan-YYYY-MM.md` / `.csv` listing every entry: transfers, receipts, payments, sales JE, bitcoin revaluation, COGS write-off. Scott approves it.
4. **Back up** (Step 10), then **dry run** — `post_plan.py --dry-run` prints every payload and the balances the plan produces.
5. **Post one test entry** — `post_plan.py --post --backed-up --only <id>`, then check it in Manager.
6. **Post the rest** — `post_plan.py --post --backed-up`. It skips anything already posted (logged in `posted-YYYY-MM.csv`, or already in Manager), so a re-run never double-posts.
7. **Recalculate** inventory in the app (Step 8), then **Step 9** and the final backup. Write `close-YYYY-MM.md`.

When entries are created directly, **Step 3 (import), Step 4b (delete both halves) and Step 5 (rules / Batch Update) don't apply**: each card payment is created as one Inter Account Transfer, and each charge is created as a Payment with its account already set. Those steps remain for any month done by hand.

Not available through the API: saved reports (create the Balance Sheet and P&L in the app) and Inventory Cost Correction (Recalculate).

---

## Before you start

- Manager is desktop-only. Nothing saves to the cloud automatically.
- Manager has **no bank feeds**. You download statement files yourself.
- Manager has **no journal entries to bank accounts**. Anything touching a bank or credit card account must be a Receipt, Payment, or Inter Account Transfer.
- Bank accounts and inventory are **control accounts** — they don't appear in the Balance Sheet Account dropdown on journal entries or starting balances.
- **Credit cards are set up as bank accounts.** They are listed under **Bank and Cash Accounts**, not in Settings → Chart of Accounts, where they all roll up into the single "Cash & cash equivalents" line.

---

## Step 1 — Download statement files

Log into each institution and export the month's transactions.

| Account | Manager account | Format available |
|---|---|---|
| BlueVine | 1005 | CSV only |
| BofA card 3044 | 2020 (with sweep 2025) | **.qbo** |
| BofA card 5787 | 2025 | CSV only |
| US Bank 3188 | 2040 | **.qfx** |
| US Bank 0312 ("Mallory") | 2015 | **.qfx** |
| US Bank 7398 | 2060 | **.qfx** |
| AmEx card 2-01002 | 2007 | **.qfx** |
| AmEx Business Line of Credit | 2310 (no import) | PDF statement only — needed for the loan split |
| Chase Ink Bus Cash | 2012 | check |

**Always prefer .qfx / .qbo over CSV.** The OFX formats carry the correct sign convention built in — purchases already negative — so no manual fixing. CSV files need preparation (Step 2).

**Download the PDF statements too.** Most cards close mid-month (BofA ~19th, AmEx card ~21st, US Bank ~14th/24th, Chase ~7th, AmEx LOC ~17th). You need them in Step 9.

Bitcoin wallets are **not** downloaded. They're handled in Step 7.

If an account had no activity, skip it.

---

## Step 2 — Prepare CSV files (only for CSV accounts)

Open the CSV in a text editor or spreadsheet before importing.

**BlueVine:**
- Rename the header `Debit/Credit` → `Amount`. Manager doesn't recognize `Debit/Credit` and the import fails with a header error.
- Signs are already correct (money out is negative).

**Bank of America:**
- Delete the top 4 rows. BofA puts a summary block ("Description / Total credits / Total debits") above the real header, and Manager reads that as the column names.
- **The 5787 CSV always contains card 3044 rows too.** Check the "Account/Card Number - last 4 digits" column. Keep only the 5787 rows — 3044 comes in on its own .qbo, and importing both would double-count those charges.
- **Flip every sign — but check the layout first.** The full BofA export shows purchases as positive and payments as negative — backwards for a credit card in Manager, where a purchase must make the balance more negative. The September 2026 download came already in Date / Description / Amount form, with no preamble and no card column, and with payments **positive** (already Manager's convention). That one must **not** be flipped. Rule: a payment to the card must end up positive.
- Use Posting Date.

Keep only Date, Description, Amount. Manager ignores extra columns but they add noise.

---

## Step 3 — Import all statements before categorizing anything

Bank and Cash Accounts → **Import bank statement** (button at bottom right of the list view).

Select the account, choose the file, click Next. Manager shows a preview: closing balance before, transaction count, closing balance after. **Verify the closing balance matches the statement** before clicking Import.

**Import everything first.** Card payments appear in two files (leaving the bank, arriving at the card) and you can't pair them until both sides exist.

**Catching up more than one month?** Importing consecutive months back to back is fine — Manager files everything by date. Import each account oldest month first and check each preview: the second month's opening balance must equal the first month's closing balance. Fix a mismatch before importing the next month.

**New account mid-year?** If an account doesn't appear in the import dropdown (2012 in July, 2060 in August):
1. Confirm it isn't already in **Settings → Chart of Accounts** as an ordinary liability — if it is, stop; the balance needs moving, not a second account.
2. Bank and Cash Accounts → **New Bank or Cash Account**: name, code, all checkboxes unchecked.
3. No starting balance needed if it was $0.00 at cutover (6/30/2026), even if the card itself is older.

---

## Step 4 — Handle transfers between your own accounts

**This is the step most likely to go wrong.** A credit card payment is one real event that imports twice.

**Don't click the blue "categorize using rules" banner yet** — a rule could categorize a card-payment receipt before it's turned into a transfer.

### 4a. Identify the pairs
Look for payments from BlueVine to a card, and the matching receipt on the card side. The two sides usually post a few days apart.

| Month | Date (BlueVine) | From | To | Amount |
|---|---|---|---|---:|
| Jul | 07/23 | BlueVine | 2025 BofA Sweep 1 | 59.71 |
| Jul | 07/17 | BlueVine | 2040 US Bank | 324.00 |
| Jul | 07/17 | BlueVine | 2015 US Bank #3 | 95.00 |
| Aug | 08/13 | BlueVine | 2007 AmEx #4 | 48.00 |
| Aug | 08/13 | BlueVine | 2040 US Bank | 339.00 |
| Aug | 08/17 | BlueVine | 2012 Chase Ink | 111.00 |
| Aug | 08/24 | BlueVine | 2025 BofA Sweep 1 | 47.99 |
| Aug | 08/25 | BlueVine | 2015 US Bank #3 | 94.00 |
| Aug | 08/26 | BlueVine | 2007 AmEx #4 | 51.00 |
| Aug | 08/14 | **2060 US Bank #2** | **BlueVine** | 2,750.00 |
| Sep | 09/02 | BlueVine | 2040 US Bank | 350.00 |
| Sep | 09/02 | BlueVine | 2060 US Bank #2 | 32.00 |
| Sep | 09/21 | BlueVine | 2015 US Bank #3 | 93.00 |
| Sep | 09/21 | BlueVine | 2025 BofA Sweep 1 | 47.99 |
| Sep | 09/23 | BlueVine | 2025 BofA Sweep 1 | 35.79 |
| Sep | 09/23 | BlueVine | 2007 AmEx #4 | 51.00 |

All three US Bank payments read "U.S. BANK, WEB PYMT" at BlueVine. Match each one to its card by amount, using the card file's "INTERNET PAYMENT THANK YOU" line, which usually posts a day or more earlier.

### 4b. Delete both imported halves
- Payments tab → delete the outgoing entry
- Receipts tab → delete the incoming entry

### 4c. Create one Inter Account Transfer
Inter Account Transfers → New Inter Account Transfer:
- Date: **use the BlueVine date** (one date for both sides)
- Description (copy from the statement)
- Paid from: source account, Amount
- Received in: destination account

**One transfer replaces two imports.** Leaving the imports and adding a transfer counts it three times.

Work one pair at a time (delete, delete, create) and watch the counts: Receipts −1, Payments −1, Inter Account Transfers +1.

### 4d. Card checks (money flowing card → BlueVine)
A US Bank "BANK CARD CHECK" deposited into BlueVine (shows there as a Mobile Deposit) is a transfer **in the other direction**: Paid from the card, Received in 1005. The check fee that comes with it ("PROMO TRANSACTION FEE", ~5%) is **not** part of the transfer — leave it as a Payment and categorize it in Step 5.

### 4e. Shareholder loans — not transfers
Money from the owners' personal accounts (e.g. "Transfer from Chase (4336)") is a **Receipt** into BlueVine with the line Account **2305 Loan from Shareholder - Scott & Mallory Sibley**. Leave the import; just set the account.

### 4f. Exception — loan payments that split
The AmEx Business Line of Credit payment ("AMERICAN EXPRESS, LOAN PMT") is **not** a transfer. It's split between principal and interest, and 2310 is a chart-of-accounts liability that an Inter Account Transfer can't reach. There is no card-side receipt to delete.

Edit the BlueVine Payment to two lines:
- Line 1: **2310 Long-term business loans** — principal
- Line 2: **6205 Credit Card & Loan Interest Paid** — interest
- Total must equal the payment (Fixed total stays checked).

**Getting the split:** the "interest" is fixed monthly loan charges, not a rate — currently **$5.50 (Plan #3189901) + $9.00 (Plan #3096499) = $14.50**, so **$233.34 principal / $14.50 interest = $247.84** while both plans run. Confirm on the LOC statement's "Costs and fees" line. The statement that covers a given payment is the one dated the **17th of the same month** (the payment drafts ~7th at AmEx, posts ~8th–10th at BlueVine). The split changes when a plan finishes its 12 charges (#3096499 ends ~Jan 2027, #3189901 ~May 2027).

**Check each card payment before assuming it's a transfer.** Straight card payoffs are transfers; LOC payments are split Payments.

---

## Step 5 — Categorize using payment rules

Payments tab → click the blue banner **"uncategorized payments which can be categorized using payment rules"**.

Rows that already match a rule show in green with **Edit Bank Rule**. For the others, click the small **New Payment Rule** button at the **end of the description text** (it's inline, not its own column). The rule categorizes it now *and* every matching transaction in future months.

**Writing good rules:**
- **Shorten the description match** to the part that repeats. `WP*WOOCOMMER`, not `WP*WOOCOMMER HF7LRD84N`. `INTEREST CHARGE ON PURCHASES`, not `INTEREST CHARGE ON PURCHASES 1; 00774`.
- **Leave the bank account filter empty** (it shows a grey "Suspense" placeholder — that means empty). Interest charges post on every card.
- Leave amount as "Any amount".

**Green is not applied.** After creating rules, tick the **header checkbox** (top-left of the table) to select all rows, then **Batch Update**. Nothing saves until you do this.

Repeat for the Receipts tab.

**Established mappings:**

| Description contains | Account |
|---|---|
| INTEREST CHARGE ON PURCHASES | 6205 Credit Card & Loan Interest Paid |
| MINIMUM INTEREST CHARGE FEE | 6205 Credit Card & Loan Interest Paid |
| PROMO TRANSACTION FEE | 6205 Credit Card & Loan Interest Paid (card-check fee) |
| INTUIT QUICKBOOKS | 6183 Office expenses - Software & apps |
| ANTHROPIC | 6183 Office expenses - Software & apps |
| X CORP. PAID FEATURES | 6183 Office expenses - Software & apps |
| WP*WOOCOMMER | 6240 Merchant account fees |
| USPS PO BOXES | 6230 Memberships, Dues & subscriptions |
| NV DEPT OF TAX | 6300 Federal/State Tax/Filing Fees |
| HARVARD BUSINESS | 6300 Federal/State Tax/Filing Fees (registered agent) |
| AIRBNB | 6363 Travel - Hotels |
| VERCEL | 6183 Office expenses - Software & apps (first seen Oct 2026) |
| GODADDY | 6183 Office expenses - Software & apps (first seen Oct 2026) |
| RESEND | 6183 Office expenses - Software & apps (first seen Oct 2026) |
| SUPABASE | 6183 Office expenses - Software & apps (first seen Oct 2026) |
| FACEBK | 6000 Advertising & Marketing (Facebook ads; account created Nov 2026) |
| ROLLO | 6270 Shipping & postage (BlueVine; first seen Nov 2026) |

**Handled by hand, not by rule:**
- Shareholder loan deposits → 2305 (Step 4e)
- Stripe payouts into BlueVine ("SHAMORY, TRANSFER") → **1105** (Step 6)
- BlueVine "Interest earned in [month]" → Interest Earned (first seen 9/1/2026)
- Card refunds and credits (e.g. the 11/9/2026 AmEx Airbnb credit, 1,803.28) → Receipt into the card, against **the account the original charge used** (6363 for Airbnb), so the expense reverses

---

## Step 6 — Sales journal entry

Recreate the monthly sales entry from the sales schedule. **Journal Entries → New Journal Entry**, dated month-end, narration "[Month] Sales".

Typical structure — credit the sales accounts, debit 1105 and the fee accounts:

| Account | Dr | Cr |
|---|---|---|
| 4000 Sales - Website | | ✓ |
| 4080 Sales - Website Shipping | | ✓ |
| 2200 Sales tax to pay | | ✓ (only if tax was actually charged) |
| 4040 Sales - Other (e.g. gift certificates) | | ✓ |
| 1105 AR - Deposit in Transit - Clearing | ✓ (Stripe/PayPal receivable) | ✓ |
| 6240 Merchant account fees | ✓ | |

August 2026 example: Dr 1105 277.30, Dr 6240 11.57 / Cr 4000 34.12, Cr 4080 69.80, Cr 4040 184.95 — total 288.87.

September 2026 example: Dr 1105 20.31 (Stripe receivable), Dr 1105 49.74 (Lightning funds, offset by a Receipt into 1050), Dr 6240 1.25 + 0.54 / Cr 4000 46.97, Cr 4080 24.87 — total 71.84. Scott's schedule also lists "Reverse Stripe receivable" (Cr 1105) and "Stripe funds deposited" (Dr 1105) for the prior month's payout. In Manager these cancel out (the BlueVine Receipt to 1105 is the real entry), so **leave both out**.

**Critical: any line that would hit a bank account must be replaced.** In QBO the OpenNode deposit debited 1050 directly. Manager won't allow it.

Instead:
1. In the journal entry, substitute **1105** for the bank account line
2. Then create a separate **Receipt** — Received in: the bank account, line Account: **1105**, same amount

Net effect is identical; the money routes through 1105 instead of hitting the bank directly.

**Stripe pays out the following month.** The Stripe receivable debited to 1105 arrives in BlueVine later as "SHAMORY, TRANSFER" — categorize that Receipt to **1105**, which clears it (e.g. August's 277.30 arrived 9/18).

**1105 at month end = genuine deposits in transit only.** $0.00 if everything has landed; otherwise it should equal the Stripe/PayPal receivable still in transit (8/31/2026: $277.30). Anything else means a sale or deposit is missing its other half.

**2200 Sales tax to pay should equal tax actually owed.** NV is paid through Q2 2026 (7/20 payment, $56.81); nothing due Q1 or Q3. 2200 at 8/31/2026 = **$13.17 = CA sales tax due 2026 YTD**. Don't credit 2200 in the sales JE unless tax was really charged.

---

## Step 7 — Bitcoin revaluation

Get the month-end BTC balance of each wallet and the month-end BTC price; compute USD value and the unrealized gain or loss per account against Manager's balance. Sanity check: each wallet's "Per Manager" value ÷ BTC balance should give the same prior month-end price. If only USD balances are given, check that every wallet with no activity rose or fell by the same percentage (September 2026: +6.378%).

**Post any real bitcoin activity first** (e.g. the Lightning sales Receipt into 1050), then revalue against the updated balance. Otherwise the sales get booked as gain. September 2026: 1050 = 1,484.44 + 49.74 sales = 1,534.18; 9/30 value 1,632.89; gain 98.71.

**Make sure the month-end wallet balance includes sats received that month.** October 2026: the 10/31 note had 1050 at 1,513.33, which was the old BTC quantity at the new price. The CryptoMachine invoice sats (0.00148599 BTC, settled 10/21 and still at OpenNode) were missing, and leaving them out would have booked 115.08 of sales proceeds as a loss. The correct value was 1,628.40. Check: if a wallet received sales and still moved by exactly the same % as the wallets with no activity, its balance is stale. The Unchained vault statements (1020, 1040, 1055, 1065) give BTC quantity and the month-end reference price.

**This cannot be one journal entry.** All bitcoin accounts are bank accounts. It becomes one Receipt (gain) or Payment (loss) per wallet.

For each account with a change:
- **Gain** → Receipt: Received in the bitcoin account, line Account **8000 Bitcoin Gain or Loss (Unrealized/Non-taxable)**
- **Loss** → Payment: Paid from the bitcoin account, line Account **8000**

Date month-end, description "Unrealized bitcoin gain" (or loss). Use **Create & add another** to keep the form open between wallets.

Accounts: 1020, 1040, 1050, 1055, 1060, 1065, and 1090 if it moved.

Also record any actual bitcoin activity (sales received, payments made) as Receipts or Payments to the appropriate income or expense account.

---

## Step 8 — Inventory movement and COGS

**Customize** → enable **Inventory Write-offs** if not already on.

Create **one write-off per COGS account** that had sales (July: wholesale and website; August: website only).

Inventory Write-offs → New Inventory Write-off:
- Date: month-end
- Description: e.g. "August COGS Website"
- One line per SKU (e.g. BK-GNB Goodnight Bitcoin Book, BK-MON If You Give a Monster a Bitcoin Book) with the **quantity sold as a positive number**
- Allocation → Account: the matching COGS account (5000 Website, 5010 Conference, 5040 Other, 5050 Amazon, 5070 Samples & Giveaways, 5080 Wholesale)

Giveaways get their own write-off to **5070** (November 2026: 16 each of GM-CARD, BK-GNB, BK-MON, BK-SAT = 110.48).

Gift certificates are not inventory — no write-off unless physical product shipped. Spare parts with no inventory item (e.g. replacement dice) get no write-off; the sale stays in revenue.

**Consignment / invoice sales** (PubKey, CryptoMachine) are booked in the month the money arrives, to 4040 Sales - Other, with COGS to 5080.

Manager computes COGS at FIFO cost automatically.

**After saving, click Recalculate** on the Inventory Items list. It opens an "Inventory Cost Correction" page; "found zero inventory unit costs to adjust" means nothing to apply.

**Don't trust the write-off total until Recalculate has run.** In September 2026 the write-off first costed BK-SAT at 0.00 (total 3.30). Recalculate flagged BK-SAT, Apply Changes fixed it (total 4.79), and a second Recalculate found zero. Check the write-off total and the Inventory Items total after this step.

---

## Step 9 — Verify

Run **Reports → Balance Sheet** at month-end and check:

- [ ] **Each bank and card balance matches its statement.** Click "Cash & cash equivalents" for the per-account list. Most card statements close before month-end, so **roll the statement balance forward**: statement balance ± activity after the closing date = Manager at month-end.
- [ ] **BofA sweep pairs:** 2020 (Cr) and 2025 (Dr) are carried over from QBO; their **net** is the 3044/5787 balance owed. Same for 2070/2075 (net should be 0).
- [ ] **1105** = genuine deposits in transit only (see Step 6)
- [ ] **2200** = sales tax actually owed (see Step 6)
- [ ] Inventory on hand matches the Inventory Items total
- [ ] **2310 matches AmEx LOC principal.** AmEx's "balance" includes loan charges posted since the last payment; principal = AmEx balance − those charges. (8/31/2026: 2310 = $1,892.32 = AmEx principal.)
- [ ] Nothing sitting in **Suspense**

Run **Reports → Profit and Loss** for the month and scan for anything odd. **Check the report title** — it keeps the last name used (e.g. it still said "July 2026 P&L" in August).

---

## Step 10 — Back up

Click **Backup** (top right). Check **Timestamp** and **Attachments**.

- Timestamp keeps every version instead of overwriting
- Attachments includes receipt files, which are not in the ledger data

**Save it into a cloud folder** (iCloud Drive, Dropbox, OneDrive) — not a local-only folder.

Do this at the end of every session, not just month-end.

---

## Corrections log

Dated in the month booked so the 7/31 Manager-to-QBO tie-out stays intact.

| Date | Entry | Why |
|---|---|---|
| 08/31/2026 | Dr 6205 6.00 / Cr 2310 6.00 | 2310 was $6.00 below AmEx LOC principal since cutover (QBO 6/30 balance $2,353.00 carried the gap). 2310 now ties to AmEx. |
| 08/31/2026 | Dr 2200 512.73 / Cr 4010 442.88, Cr 4040 69.85 | $442.88 April 2026 conference sales miscoded to 2200 in QBO; $69.85 remaining unsupported 2200 balance from QBO cutover. Leaves 2200 = $13.17 CA tax due. Increases 2026 revenue by $512.73 — note for the tax file. |

---

## Carry forward to December 2026

November 2026 closed 12/15/2026. All Step 9 checks passed; see `months/2026-11/close-2026-11.md`. December opening balances are in `months/2026-12/opening-balances.csv`. **December is the year-end close**, so the "Year-end additions" below apply.

- **Stripe holds $253.17** ($20.31 from October + $232.86 net November activity, including the PubKey $175.93). There have been no payouts since August. When BlueVine shows "SHAMORY, TRANSFER", post it as a Receipt to **1105**. 1105 at 11/30/2026 = $253.17.
- **AmEx LOC payment ~12/8** (due 12/08): $247.84 → **$233.34 to 2310 / $14.50 to 6205** (#3096499 charge 10 of 12, #3189901 charge 7 of 12; confirm on the 12/17 statement). 2310 should end December at **$1,192.30 − 233.34 = $958.96**.
- **Card payments for the December statements** (pair each with BlueVine as a transfer, at the BlueVine date):
  - 0312 (2015): $92.00 due 12/10. The 12/13 qfx ledger already reflects it.
  - 3188 (2040): $319.00 due 12/22.
  - 7398 (2060): $35.00 due 12/22. The 12/13 qfx ledger already reflects it.
  - AmEx (2007): the $35.00 minimum due 12/16 was paid 11/25 and is already posted (T5, November).
  - BofA 5787 (2025): the 11/19 statement's $16.13 was paid 11/20 (T4, November). The next statement (~12/19) should show $14.25 (X Corp 8.00 + WooCommerce 6.25).
- 1050 OpenNode holds **0.02102783 BTC**, unchanged since October. Value the 12/31 balance from that quantity unless OpenNode shows activity.
- Use the BTC month-end reference price on the Unchained vault statements. 11/30/2026 price: 59,523.48.
- **New in November:** account **6000 Advertising & Marketing** (Facebook ads), mappings for FACEBK and ROLLO, 5070 for giveaways, and refunds booked against the original account. All are in the tables above.
- **Raw downloads:** the US Bank .qfx files keep old month names (e.g. "Sept 2026") but held November data. The prep script ignores file names, so this is fine. The BofA 5787 CSV came as the full export again, and `prep_statements.py` handles that now.
- 11/30/2026 balances to open December: BlueVine 620.82; Cash & cash equivalents 66,651.33; Inventory 17,567.72; 1105 253.17; 2200 13.17; 2310 1,192.30.

---

## Year-end additions

- Physical inventory count; reconcile to the Inventory Quantity Summary and adjust for variance
- Depreciation entry to 6460 if applicable
- Run the reports for the 1120-S (see tax notes)
- Note the 8/31/2026 2200 reclass ($512.73 added to revenue) for the preparer

---

## Quirks reference

| Situation | What to do |
|---|---|
| CSV import fails on header | Rename amount column to `Amount`; delete preamble rows |
| CSV signs look backwards | Full BofA export needs every sign flipped; .qbo/.qfx do not. Check first: card payments must end up positive |
| Write-off cost looks low | Run Recalculate, apply, re-check the write-off total |
| One file, two cards | Split by the card-number column; drop 3044 rows from the 5787 CSV |
| Account missing from import dropdown | Create it under Bank and Cash Accounts (check Chart of Accounts first) |
| Can't find a card in Chart of Accounts | Cards live under Bank and Cash Accounts; Chart of Accounts only shows "Cash & cash equivalents" |
| Bank account not in a JE dropdown | Bank accounts are control accounts — use Receipt/Payment/Transfer instead |
| Can't find "New Payment Rule" | It's a small button at the end of the description text |
| Rows green but banner still showing | Tick the header checkbox, then Batch Update |
| Inventory total looks stale | Click Recalculate on the Inventory Items list |
| Card payment imported twice | Delete both halves, create one Inter Account Transfer |
| Card check deposited to BlueVine | Transfer from the card to 1005; fee stays as a Payment to 6205 |
| 1105 not zero | Fine if it equals Stripe/PayPal in transit; otherwise a sale or deposit is missing its other half |
| Statement balance ≠ Manager at month-end | Statement closed mid-month — roll forward with post-close activity |
| 2310 ≠ AmEx balance | Subtract loan charges posted since the last payment, then compare |
