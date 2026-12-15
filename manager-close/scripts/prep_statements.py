"""Normalize a month's raw statement downloads into prepped/ (never touches raw/).

  python3 scripts/prep_statements.py --month 2026-09

Reads months/YYYY-MM/raw/ files named "Acct NNNN ..." (.csv, .qfx, .qbo) and writes:
  prepped/NNNN.csv            Date,Description,Amount in Manager's sign convention
  prepped/all-transactions.csv  every row with account code, source file and FITID
  prepped/summary.csv         per account: opening, activity, closing, file ledger balance

Opening balances come from months/YYYY-MM/opening-balances.csv. Descriptions for
OFX files follow Manager's importer ("NAME MEMO TRNTYPE") so payment rules match.
Rows dated outside the month are dropped and reported.
"""
import argparse
import csv
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def parse_ofx(text):
    """Parse .qfx/.qbo (SGML or XML). Returns (rows, ledger_balance)."""
    rows = []
    for block in re.findall(r"<STMTTRN>(.*?)</STMTTRN>", text, re.S):
        f = {k: v.strip() for k, v in re.findall(r"<(\w+(?:\.\w+)?)>([^<\r\n]*)", block)}
        desc = " ".join(p for p in (f.get("NAME"), f.get("MEMO"), f.get("TRNTYPE")) if p)
        rows.append({
            "date": datetime.strptime(f["DTPOSTED"][:8], "%Y%m%d").date().isoformat(),
            "description": desc,
            "amount": round(float(f["TRNAMT"]), 2),
            "fitid": f.get("FITID", ""),
            "card": f.get("CARDNUM", ""),
        })
    m = re.search(r"<LEDGERBAL>.*?<BALAMT>([-\d.]+).*?<DTASOF>(\d{8})", text, re.S)
    ledger = (float(m.group(1)), datetime.strptime(m.group(2), "%Y%m%d").date().isoformat()) if m else None
    return rows, ledger


def parse_date(s):
    for fmt in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"unrecognized date {s!r}")


def parse_csv(path, code, notes):
    """BlueVine and BofA CSVs. Handles BofA's summary preamble and card column if present."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    # The header is the first row with a date column anywhere in it (the full BofA
    # export starts its header with "CardHolder Name", after a summary preamble).
    date_names = {"Date", "Posted Date", "Posting Date"}
    start = next(i for i, l in enumerate(lines)
                 if date_names & {c.strip() for c in next(csv.reader([l]), [])})
    if start:
        notes.append(f"{path.name}: skipped {start} preamble row(s)")
    reader = csv.DictReader(lines[start:])
    cols = reader.fieldnames
    date_col = next(c for c in cols if c in ("Posting Date", "Posted Date", "Date"))
    desc_col = next(c for c in cols if c in ("Description", "Payee"))
    amt_col = next(c for c in cols if c in ("Amount", "Debit/Credit"))
    card_col = next((c for c in cols if "Card Number" in c), None)
    is_bofa = code in ("2020", "2025")
    # Original BofA exports carry a card-number column and show purchases positive.
    flip = is_bofa and card_col is not None
    if is_bofa and not flip:
        notes.append(f"{path.name}: no card-number column, so 3044 rows can't be filtered and "
                     f"signs were left as downloaded (payments positive = Manager convention)")
    rows = []
    for r in reader:
        if card_col and code == "2025" and not r[card_col].strip().endswith("5787"):
            notes.append(f"{path.name}: dropped card {r[card_col].strip()} row {r[desc_col]} {r[amt_col]}")
            continue
        amt = float(r[amt_col].replace(",", ""))
        rows.append({"date": parse_date(r[date_col]), "description": r[desc_col].strip(),
                     "amount": round(-amt if flip else amt, 2), "fitid": "", "card": ""})
    return rows, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", required=True, help="YYYY-MM")
    args = ap.parse_args()

    mdir = ROOT / "months" / args.month
    raw, out = mdir / "raw", mdir / "prepped"
    out.mkdir(exist_ok=True)
    with open(mdir / "opening-balances.csv", newline="") as f:
        opening = {r["code"]: (r["name"], float(r["balance"])) for r in csv.DictReader(f)}

    notes, all_rows, summary = [], [], []
    for path in sorted(raw.iterdir()):
        m = re.match(r"Acct (\d{4})\b", path.name)
        ext = path.suffix.lower()
        if not m or ext not in (".csv", ".qfx", ".qbo"):
            continue
        code = m.group(1)
        if ext == ".csv":
            rows, ledger = parse_csv(path, code, notes)
        else:
            rows, ledger = parse_ofx(path.read_text(encoding="latin-1"))
        kept = [r for r in rows if r["date"].startswith(args.month)]
        for r in rows:
            if r not in kept:
                notes.append(f"{path.name}: dropped out-of-month row {r['date']} {r['description']} {r['amount']}")
        kept.sort(key=lambda r: r["date"])

        with open(out / f"{code}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Date", "Description", "Amount"])
            w.writerows([r["date"], r["description"], f"{r['amount']:.2f}"] for r in kept)
        all_rows += [{"account": code, "source": path.name, **r} for r in kept]

        name, open_bal = opening.get(code, ("?", 0.0))
        activity = round(sum(r["amount"] for r in kept), 2)
        summary.append({
            "account": code, "name": name, "rows": len(kept), "opening": f"{open_bal:.2f}",
            "activity": f"{activity:.2f}", "closing": f"{open_bal + activity:.2f}",
            "file_ledger_balance": f"{ledger[0]:.2f}" if ledger else "",
            "ledger_as_of": ledger[1] if ledger else "",
        })

    with open(out / "all-transactions.csv", "w", newline="") as f:
        w = csv.DictWriter(f, ["account", "date", "description", "amount", "source", "fitid", "card"])
        w.writeheader()
        w.writerows(sorted(all_rows, key=lambda r: (r["date"], r["account"])))
    with open(out / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    print(f"{'Acct':<6}{'Rows':>5}{'Opening':>13}{'Activity':>11}{'Closing':>13}{'File bal':>13}  as of")
    for s in summary:
        print(f"{s['account']:<6}{s['rows']:>5}{float(s['opening']):>13,.2f}{float(s['activity']):>11,.2f}"
              f"{float(s['closing']):>13,.2f}{s['file_ledger_balance']:>13}  {s['ledger_as_of']}")
    print("\nNotes:" if notes else "\nNo notes.")
    for n in notes:
        print(" -", n)


if __name__ == "__main__":
    sys.exit(main())
