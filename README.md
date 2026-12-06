# CSV Cleaner

A small command-line tool that turns a messy customer or orders spreadsheet into clean, consistent data. It needs only Python 3, with no libraries to install.

## What it fixes

| Problem | Before | After |
|---|---|---|
| Messy headers | `  Customer Name `, `E-mail Address` | `customer_name`, `email` |
| Inconsistent names | `  rahul SHARMA `, `mohammed  irfan` | `Rahul Sharma`, `Mohammed Irfan` |
| Email case and spaces | `Rahul.Sharma@Gmail.com ` | `rahul.sharma@gmail.com` |
| Phone formats | `98765 43210`, `09988776655`, `(+91) 90000 11111` | `+919876543210`, `+919988776655`, `+919000011111` |
| Mixed date formats | `05/11/2026`, `7 Nov 2026`, `15-11-2026` | `2026-11-05`, `2026-11-07`, `2026-11-15` |
| Currency text | `₹1,200.50`, `Rs 850`, `₹ 3,499` | `1200.50`, `850.00`, `3499.00` |
| Empty and duplicate rows | present | removed |

Bad values (an invalid email, a 5-digit phone, the amount "abc") are **not silently deleted**. They are listed in a separate issues file so a person can review them.

## Usage

```
py clean_csv.py sample_messy.csv
```

Output:

```
Read 8 rows -> wrote 6 clean rows to sample_messy_clean.csv
  removed 1 empty and 1 duplicate rows
  3 problem(s) flagged for review in sample_messy_issues.csv
```

Dates are read day-first (Indian style) by default. Add `--monthfirst` for US-style files.

## Files

- `clean_csv.py`: the tool
- `sample_messy.csv`: example input
- `sample_messy_clean.csv`: cleaned output
- `sample_messy_issues.csv`: rows flagged for review
