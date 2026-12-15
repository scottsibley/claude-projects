"""Post an approved month plan (months/YYYY-MM/plan-YYYY-MM.csv) to Manager.

  python3 scripts/post_plan.py --month 2026-09 --dry-run
  python3 scripts/post_plan.py --month 2026-09 --post --backed-up

--dry-run prints every payload it would send plus the balances the plan
produces; nothing is written. --post creates the entries, one at a time, and
stops at the first error. It requires --backed-up as a reminder that Manager
must be backed up first.

Safety:
  - Every account code and item code must resolve in Manager, or nothing runs.
  - Journal entries must balance; split payments must sum to their total.
  - An entry already in Manager (same type, date, bank account, description,
    amount) is reported and skipped, so a re-run never double-posts.
  - Each created entry is appended to months/YYYY-MM/posted-YYYY-MM.csv with
    its Manager key; ids in that log are skipped on later runs.

Plan CSV columns: id,type,date,description,from_account,to_account,
line_account,amount,item,qty,source. Rows sharing an id form one entry.
Journal entry amounts: positive = debit, negative = credit.
"""
import argparse
import csv
import json
import sys
from collections import OrderedDict, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from manager_api import ManagerAPI  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

FORMS = {
    "Inter Account Transfer": "inter-account-transfer-form",
    "Receipt": "receipt-form",
    "Payment": "payment-form",
    "Journal Entry": "journal-entry-form",
    "Inventory Write-off": "inventory-write-off-form",
}


def money(x):
    return round(float(x), 2)


class Lookup:
    """Code -> Manager key for bank accounts, chart of accounts and inventory items."""

    def __init__(self, api):
        self.bank = {a["code"]: (a["key"], a["name"])
                     for a in api.get_all("bank-and-cash-accounts", fields=["Code", "Name", "ActualBalance"])}
        self.balances = {a["code"]: a["actualBalance"]["value"]
                         for a in api.get_all("bank-and-cash-accounts", fields=["Code", "ActualBalance"])}
        self.coa = {a["code"]: (a["key"], a["name"]) for a in api.get_all("chart-of-accounts") if a.get("code")}
        self.items = {i["itemCode"]: (i["key"], i["itemName"])
                      for i in api.get_all("inventory-items", fields=["ItemCode", "ItemName"])}
        self.missing = []

    def _get(self, table, code, kind):
        if code not in table:
            self.missing.append(f"{kind} {code}")
            return (None, f"?{code}")
        return table[code]

    def bank_key(self, code):
        return self._get(self.bank, code, "bank account")[0]

    def account_key(self, code):
        return self._get(self.coa, code, "account")[0]

    def item_key(self, code):
        return self._get(self.items, code, "inventory item")[0]

    def name(self, code):
        return (self.bank.get(code) or self.coa.get(code) or self.items.get(code) or ("", f"?{code}"))[1]


def load_plan(path):
    entries = OrderedDict()
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            entries.setdefault(r["id"], []).append(r)
    return entries


def build(entry_id, rows, lk):
    """Return (form, payload, summary_lines, match_key) for one planned entry."""
    h = rows[0]
    typ, date = h["type"], f"{h['date']}T00:00:00"
    if any(r["type"] != typ or r["date"] != h["date"] for r in rows):
        sys.exit(f"{entry_id}: rows disagree on type or date")

    if typ == "Inter Account Transfer":
        amt = money(h["amount"])
        payload = {"Date": date, "Description": h["description"],
                   "PaidFrom": lk.bank_key(h["from_account"]), "CreditAmount": amt,
                   "ReceivedIn": lk.bank_key(h["to_account"])}
        summary = [f"{h['from_account']} {lk.name(h['from_account'])}  ->  {h['to_account']} {lk.name(h['to_account'])}  {amt:,.2f}"]
        match = (typ, h["date"], h["from_account"], h["to_account"], amt)

    elif typ in ("Receipt", "Payment"):
        bank_code = h["to_account"] if typ == "Receipt" else h["from_account"]
        lines = [{"Account": lk.account_key(r["line_account"]), "Amount": money(r["amount"])} for r in rows]
        total = money(sum(l["Amount"] for l in lines))
        payload = {"Date": date, ("ReceivedIn" if typ == "Receipt" else "PaidFrom"): lk.bank_key(bank_code),
                   "Description": h["description"], "Lines": lines,
                   "FixedTotal": True, "FixedTotalAmount": total}
        verb = "into" if typ == "Receipt" else "from"
        summary = [f"{verb} {bank_code} {lk.name(bank_code)}  total {total:,.2f}"]
        summary += [f"    line {r['line_account']} {lk.name(r['line_account'])}  {money(r['amount']):,.2f}" for r in rows]
        match = (typ, h["date"], bank_code, total)

    elif typ == "Journal Entry":
        lines, dr, cr = [], 0.0, 0.0
        for r in rows:
            a = money(r["amount"])
            side = "Debit" if a > 0 else "Credit"
            lines.append({"Account": lk.account_key(r["line_account"]), side: abs(a)})
            dr, cr = (dr + a, cr) if a > 0 else (dr, cr - a)
        if round(dr - cr, 2) != 0:
            sys.exit(f"{entry_id}: journal entry does not balance (Dr {dr:.2f} / Cr {cr:.2f})")
        payload = {"Date": date, "Narration": h["description"], "Lines": lines}
        summary = [f"    {'Dr' if money(r['amount']) > 0 else 'Cr'} {r['line_account']} {lk.name(r['line_account'])}  "
                   f"{abs(money(r['amount'])):,.2f}" for r in rows]
        summary.append(f"    balanced: Dr {dr:,.2f} = Cr {cr:,.2f}")
        match = (typ, h["date"], round(dr, 2))

    elif typ == "Inventory Write-off":
        alloc = {r["line_account"] for r in rows}
        if len(alloc) != 1:
            sys.exit(f"{entry_id}: write-off rows must share one allocation account")
        alloc = alloc.pop()
        payload = {"Date": date, "Description": h["description"],
                   "Items": [{"InventoryItem": lk.item_key(r["item"]), "Qty": float(r["qty"])} for r in rows],
                   "Allocation": lk.account_key(alloc)}
        summary = [f"allocation {alloc} {lk.name(alloc)}"]
        summary += [f"    {r['item']} {lk.name(r['item'])}  qty {r['qty']}" for r in rows]
        match = (typ, h["date"], h["description"])

    else:
        sys.exit(f"{entry_id}: unknown type {typ!r}")

    return FORMS[typ], payload, summary, match


def existing_entries(api, month):
    """Match keys for entries already in Manager during the month (for duplicate detection)."""
    code = lambda s: (s or "").split(" - ")[0]
    found = set()
    for r in api.get_all("inter-account-transfers"):
        if r["date"].startswith(month):
            found.add(("Inter Account Transfer", r["date"], code(r["paidFrom"]), code(r["receivedIn"]), money(r["amount"]["value"])))
    for r in api.get_all("receipts"):
        if r["date"].startswith(month):
            found.add(("Receipt", r["date"], code(r["receivedIn"]["name"]), money(r["amount"]["value"])))
    for r in api.get_all("payments"):
        if r["date"].startswith(month):
            found.add(("Payment", r["date"], code(r["paidFrom"]), money(r["amount"]["value"])))
    for r in api.get_all("journal-entries"):
        if r["date"].startswith(month):
            found.add(("Journal Entry", r["date"], money(r["debit"]["value"])))
    for r in api.get_all("inventory-write-offs"):
        if r["date"].startswith(month):
            found.add(("Inventory Write-off", r["date"], r["description"]))
    return found


def projected_balances(entries, start):
    bal = defaultdict(float, start)
    for rows in entries.values():
        for r in rows:
            a = money(r["amount"] or 0)
            if r["type"] == "Inter Account Transfer":
                bal[r["from_account"]] -= a
                bal[r["to_account"]] += a
            elif r["type"] == "Receipt":
                bal[r["to_account"]] += a
            elif r["type"] == "Payment":
                bal[r["from_account"]] -= a
    return bal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", required=True, help="YYYY-MM")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="print what would be sent; write nothing")
    mode.add_argument("--post", action="store_true", help="create the entries in Manager")
    ap.add_argument("--backed-up", action="store_true", help="confirm Manager was backed up (required with --post)")
    ap.add_argument("--only", help="comma-separated plan ids to limit the run to")
    args = ap.parse_args()
    if args.post and not args.backed_up:
        sys.exit("Back up Manager first (Backup -> Timestamp + Attachments, cloud folder), then pass --backed-up.")

    mdir = ROOT / "months" / args.month
    plan_path = mdir / f"plan-{args.month}.csv"
    log_path = mdir / f"posted-{args.month}.csv"
    entries = load_plan(plan_path)
    if args.only:
        wanted = set(args.only.split(","))
        entries = OrderedDict((k, v) for k, v in entries.items() if k in wanted)

    api = ManagerAPI()
    lk = Lookup(api)
    built = OrderedDict((eid, build(eid, rows, lk)) for eid, rows in entries.items())
    if lk.missing:
        sys.exit("Codes not found in Manager: " + ", ".join(sorted(set(lk.missing))) + ". Nothing sent.")

    already_logged = set()
    if log_path.exists():
        with open(log_path, newline="") as f:
            already_logged = {r["id"] for r in csv.DictReader(f)}
    in_manager = existing_entries(api, args.month)

    print(f"{'DRY RUN' if args.dry_run else 'POSTING'}: {plan_path.name}, {len(built)} entries\n")
    to_send = []
    for eid, (form, payload, summary, match) in built.items():
        h = entries[eid][0]
        status = ("SKIP (in posted log)" if eid in already_logged
                  else "SKIP (already in Manager)" if match in in_manager
                  else "would create" if args.dry_run else "create")
        print(f"[{eid}] {h['type']}  {h['date']}  {h['description'][:70]}  -> {status}")
        for line in summary:
            print("   ", line)
        if args.dry_run:
            print("    POST", form, json.dumps(payload))
        print()
        if not status.startswith("SKIP"):
            to_send.append((eid, form, payload))

    # Balances the plan produces, from Manager's current balances (only valid
    # while none of the plan is posted yet).
    if not already_logged and not any(m in in_manager for *_, m in built.values()):
        proj = projected_balances(entries, lk.balances)
        print(f"{'Acct':<6}{'Account':<50}{'Now':>13}{'After plan':>13}")
        for c in sorted(proj):
            print(f"{c:<6}{lk.name(c)[:49]:<50}{lk.balances.get(c, 0):>13,.2f}{proj[c]:>13,.2f}")
        print(f"{'':<6}{'Total':<50}{sum(lk.balances.values()):>13,.2f}{sum(proj.values()):>13,.2f}\n")

    if args.dry_run:
        print(f"Dry run complete: {len(to_send)} entries would be created. Nothing was sent.")
        return

    new_log = not log_path.exists()
    with open(log_path, "a", newline="") as f:
        w = csv.writer(f)
        if new_log:
            w.writerow(["id", "type", "form", "key", "posted_at"])
        for eid, form, payload in to_send:
            try:
                resp = api.create(form, payload)
            except RuntimeError as e:
                sys.exit(f"[{eid}] {e}\nStopped. Entries before this one were created and are in {log_path.name}.")
            key = resp.get("Key") or resp.get("key") or resp.get("id") or ""
            w.writerow([eid, entries[eid][0]["type"], form, key, datetime.now().isoformat(timespec="seconds")])
            f.flush()
            print(f"[{eid}] created {key}")
    print(f"\nDone: {len(to_send)} created. Log: {log_path}")


if __name__ == "__main__":
    main()
