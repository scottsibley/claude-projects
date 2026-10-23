"""Read-only: compare Manager's Bank and Cash Account balances to a month's
opening balances (prior month-end), from months/YYYY-MM/opening-balances.csv.

  python3 scripts/check_balances.py --month 2026-09

Manager's list endpoint only reports the current balance, so the check is valid
only while nothing is dated on or after the first of the month. The script
verifies that first and refuses to compare otherwise.
"""
import argparse
import csv
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from manager_api import ManagerAPI  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# Every entry that can move a bank or card balance.
BANK_ENTRY_ENDPOINTS = ["receipts", "payments", "inter-account-transfers"]


def latest_date(api, endpoint):
    data = api.get(endpoint, pageSize=1, sortBy="Date", sortByDesc="true")
    rows = [r for v in data.values() if isinstance(v, list) for r in v]
    return rows[0]["date"] if rows else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", required=True, help="YYYY-MM being closed")
    args = ap.parse_args()

    month_start = date.fromisoformat(f"{args.month}-01").isoformat()
    expected_file = ROOT / "months" / args.month / "opening-balances.csv"
    with open(expected_file, newline="") as f:
        expected = {r["code"]: (r["name"], float(r["balance"])) for r in csv.DictReader(f)}

    api = ManagerAPI()

    later = {ep: d for ep in BANK_ENTRY_ENDPOINTS if (d := latest_date(api, ep)) and d >= month_start}
    if later:
        sys.exit(f"Entries dated {month_start} or later exist ({later}); current balances "
                 f"are no longer the opening balances. Compare against a Balance Sheet instead.")

    accounts = api.get_all("bank-and-cash-accounts", fields=["Code", "Name", "ActualBalance"])
    actual = {a.get("code") or "": (a["name"], a["actualBalance"]["value"]) for a in accounts}

    print(f"Opening balances for {args.month} (Manager balance vs {expected_file.name})\n")
    print(f"{'Code':<6}{'Account':<50}{'Expected':>13}{'Manager':>13}{'Diff':>10}")
    mismatches = 0
    for code in sorted(set(expected) | set(actual)):
        name = (actual.get(code) or expected.get(code))[0]
        exp = expected.get(code, (None, None))[1]
        act = actual.get(code, (None, None))[1]
        diff = None if exp is None or act is None else round(act - exp, 2)
        ok = diff == 0
        mismatches += not ok
        fmt = lambda v: f"{v:,.2f}" if v is not None else "missing"
        print(f"{code:<6}{name[:49]:<50}{fmt(exp):>13}{fmt(act):>13}"
              f"{(fmt(diff) if diff is not None else '-'):>10}{'' if ok else '  <-- CHECK'}")
    tot_e = sum(v[1] for v in expected.values())
    tot_a = sum(v[1] for v in actual.values())
    print(f"{'':<6}{'Total':<50}{tot_e:>13,.2f}{tot_a:>13,.2f}{round(tot_a - tot_e, 2):>10,.2f}")
    print(f"\n{'All match.' if not mismatches else f'{mismatches} account(s) differ.'}")
    sys.exit(1 if mismatches else 0)


if __name__ == "__main__":
    main()
