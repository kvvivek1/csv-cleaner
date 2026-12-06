"""
clean_csv.py: turn a messy customer/orders CSV into a clean, consistent one.

What it fixes:
  * column names     -> snake_case ("  Customer Name " -> "customer_name")
  * stray whitespace -> trimmed everywhere, repeated spaces collapsed
  * names / cities   -> Title Case
  * emails           -> lowercase, flagged if invalid
  * phone numbers    -> +91XXXXXXXXXX (Indian 10-digit mobile), flagged if invalid
  * dates            -> ISO format YYYY-MM-DD (accepts many input formats)
  * amounts          -> plain numbers ("₹1,200.50", "Rs 850" -> 1200.50, 850.00)
  * empty rows       -> removed
  * duplicate rows   -> removed (detected after cleaning)

Rows with problems are kept but listed in an issues report, so nothing is
silently thrown away.

Usage:
    py clean_csv.py input.csv                      # writes input_clean.csv + input_issues.csv
    py clean_csv.py input.csv -o out.csv --dayfirst

Only the Python standard library is used: nothing to install.
"""

import argparse
import csv
import re
import sys
from datetime import datetime
from pathlib import Path

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")

DATE_FORMATS_DAYFIRST = [
    "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
    "%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y", "%d/%m/%y",
]
DATE_FORMATS_MONTHFIRST = [
    "%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%m-%d-%Y",
    "%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y", "%m/%d/%y",
]


def snake_case(header: str) -> str:
    h = re.sub(r"\(.*?\)", "", header)          # drop "(INR)" etc.
    h = re.sub(r"[^0-9a-zA-Z]+", "_", h.strip())
    h = h.strip("_").lower()
    aliases = {"e_mail_address": "email", "email_address": "email",
               "phone_no": "phone", "phone_number": "phone", "mobile": "phone"}
    return aliases.get(h, h)


def squash(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def clean_name(value: str) -> str:
    return squash(value).title()


def clean_email(value: str):
    v = squash(value).lower().replace(" ", "")
    if not v:
        return "", None
    return v, (None if EMAIL_RE.match(v) else "invalid email")


def clean_phone(value: str):
    digits = re.sub(r"\D", "", value or "")
    if not digits:
        return "", None
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10 and digits[0] in "6789":
        return "+91" + digits, None
    return squash(value), "invalid phone"


def clean_date(value: str, dayfirst: bool):
    v = squash(value)
    if not v:
        return "", None
    formats = DATE_FORMATS_DAYFIRST if dayfirst else DATE_FORMATS_MONTHFIRST
    for fmt in formats:
        try:
            return datetime.strptime(v, fmt).date().isoformat(), None
        except ValueError:
            continue
    return v, "unrecognised date"


def clean_amount(value: str):
    v = squash(value)
    if not v:
        return "", None
    stripped = re.sub(r"(?i)(rs\.?|inr|₹)", "", v).replace(",", "").strip()
    try:
        return f"{float(stripped):.2f}", None
    except ValueError:
        return v, "invalid amount"


def pick_cleaner(column: str):
    """Choose a cleaning function based on the column name."""
    if "email" in column:
        return "email"
    if "phone" in column or "mobile" in column:
        return "phone"
    if "date" in column:
        return "date"
    if "amount" in column or "price" in column or "total" in column:
        return "amount"
    if "name" in column or "city" in column:
        return "name"
    return "text"


def clean_file(src: Path, dst: Path, issues_path: Path, dayfirst: bool) -> dict:
    with src.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        raw_headers = next(reader)
        rows = list(reader)

    headers = [snake_case(h) for h in raw_headers]
    kinds = [pick_cleaner(h) for h in headers]

    cleaned, issues, seen = [], [], set()
    stats = {"rows_in": len(rows), "empty_removed": 0, "duplicates_removed": 0}

    for line_no, row in enumerate(rows, start=2):        # line 1 is the header
        if not any(cell.strip() for cell in row):
            stats["empty_removed"] += 1
            continue
        row = (row + [""] * len(headers))[: len(headers)]
        out, row_problems = [], []
        for cell, col, kind in zip(row, headers, kinds):
            if kind == "email":
                val, err = clean_email(cell)
            elif kind == "phone":
                val, err = clean_phone(cell)
            elif kind == "date":
                val, err = clean_date(cell, dayfirst)
            elif kind == "amount":
                val, err = clean_amount(cell)
            elif kind == "name":
                val, err = clean_name(cell), None
            else:
                val, err = squash(cell), None
            out.append(val)
            if err:
                row_problems.append(f"{col}: {err} ({cell.strip()!r})")

        key = tuple(out)
        if key in seen:
            stats["duplicates_removed"] += 1
            continue
        seen.add(key)
        cleaned.append(out)
        for p in row_problems:
            issues.append([line_no, p])

    with dst.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(cleaned)

    with issues_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source_line", "problem"])
        w.writerows(issues)

    stats.update(rows_out=len(cleaned), issues=len(issues))
    return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Clean a messy CSV file.")
    ap.add_argument("input", type=Path)
    ap.add_argument("-o", "--output", type=Path)
    ap.add_argument("--monthfirst", action="store_true",
                    help="read 05/11/2026 as May 11 (default: 5 November)")
    args = ap.parse_args(argv)

    if not args.input.exists():
        print(f"error: {args.input} not found", file=sys.stderr)
        return 1
    out = args.output or args.input.with_name(args.input.stem + "_clean.csv")
    issues = out.with_name(out.stem.replace("_clean", "") + "_issues.csv")

    s = clean_file(args.input, out, issues, dayfirst=not args.monthfirst)
    print(f"Read {s['rows_in']} rows -> wrote {s['rows_out']} clean rows to {out.name}")
    print(f"  removed {s['empty_removed']} empty and {s['duplicates_removed']} duplicate rows")
    print(f"  {s['issues']} problem(s) flagged for review in {issues.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
