# page_reader.py
# Reads the sport table from every newer-format UKAD PDF (2025/26 onwards) in data/raw,
# saves each one as a raw CSV in data/interim, and checks the numbers against UKAD's own totals.
#
# How to run it (from the ukad_testing folder):  python src/page_reader.py
#
# Why positions, not a rule: a blank cell disappears from the PDF text, so "Judo 13 13"
# could be IC = 13 or OOC = 13. Instead, each number goes into the column whose header
# it sits under on the page. No guessing.


import csv              # writes the CSV files
import re               # text patterns: used to spot numbers like 4, 143, 1,665
from pathlib import Path  # handles folder and file paths on Windows and Mac alike
import pdfplumber       # opens PDFs and gives every word with its position on the page


# Folders: work them out from where this script lives (src/), so it runs from anywhere
ROOT = Path(__file__).resolve().parent.parent   # the ukad_testing folder
RAW = ROOT / "data" / "raw"                     # where the PDFs are
OUT = ROOT / "data" / "interim"                 # where the CSVs go
OUT.mkdir(parents=True, exist_ok=True)          # create data/interim if it isn't there

NUM = re.compile(r"^[\d,]+$")   # a "number word": only digits and commas, e.g. 1,665
LINE_GAP = 3                    # words whose tops are within 3 points are on the same line


# ---------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------

def centre(words):
    """Middle of a word (or group of words) across the page, in points from the left edge."""
    return (min(w["x0"] for w in words) + max(w["x1"] for w in words)) / 2


def group_into_lines(words):
    """pdfplumber gives a flat list of words; group them into lines, left to right."""
    words = sorted(words, key=lambda w: (w["top"], w["x0"]))   # top to bottom, then left to right
    lines, current = [], []
    for w in words:
        # a word that sits lower than the current line starts a new line
        if current and abs(w["top"] - current[0]["top"]) > LINE_GAP:
            lines.append(current)
            current = []
        current.append(w)
    if current:
        lines.append(current)
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def find_header(line):
    """If this line is the table header, return the centre of each number column; else None.
    Header looks like: Sport | In-Competition | Out-of-Competition | Q4 Total"""
    texts = [w["text"] for w in line]
    if "In-Competition" not in texts or "Out-of-Competition" not in texts:
        return None
    i_ic = texts.index("In-Competition")
    i_ooc = texts.index("Out-of-Competition")
    total_words = line[i_ooc + 1:]               # everything after OOC, e.g. "Q4" "Total"
    return {
        "ic": centre([line[i_ic]]),
        "ooc": centre([line[i_ooc]]),
        "total": centre(total_words),
    }


def read_row(line, cols):
    """Turn one line into a table row, or return None if it isn't one.
    A row = name words first, then 1 to 3 number words at the end, e.g.
    'Rugby Union (WRU) 11 70 81'  or  'Judo 13 13' (one cell blank)."""
    texts = [w["text"] for w in line]

    # how many number words sit at the END of the line?
    n = 0
    while n < len(texts) and NUM.match(texts[-1 - n]):
        n += 1
    if n == 0 or n > 3 or n == len(texts):
        return None      # no numbers, too many, or no name -> not a row
    if any(NUM.match(t) for t in texts[:-n]):
        return None      # a number inside the name, e.g. "January 2026 Page 3 of 4" -> footer, not a row

    row = {"label": " ".join(texts[:-n]), "ic": "", "ooc": "", "total": ""}
    for w in line[-n:]:
        # put the number in the column whose header is closest across the page
        col = min(cols, key=lambda c: abs(cols[c] - centre([w])))
        if row[col] != "":
            return "CLASH"   # two numbers landed in the same column -> layout problem, flag it
        row[col] = w["text"].replace(",", "")   # drop the comma: "1,665" -> "1665"
    return row


# ---------------------------------------------------------------
# Read one PDF
# ---------------------------------------------------------------

def read_pdf(path):
    """Return (rows, problems) for one PDF. rows is a list of dicts, in table order."""
    rows, problems = [], []
    cols = None            # column centres, set when we find the header
    in_table = False       # are we currently inside the sport table?
    seen_subtotal = False  # once past "Sub-total", the first non-row line ends the table

    with pdfplumber.open(path) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):   # page_no counts from 1, like the viewer
            for line in group_into_lines(page.extract_words()):

                header = find_header(line)
                if header:                 # header found (it may repeat at the top of page 3)
                    cols, in_table = header, True
                    continue
                if not in_table:
                    continue               # still in the text before the table, or after it

                row = read_row(line, cols)
                if row == "CLASH":
                    problems.append(f"page {page_no}: two numbers in one column: {' '.join(w['text'] for w in line)}")
                    continue
                if row is None:
                    if seen_subtotal:
                        in_table = False   # end of the table (e.g. the "Adverse Analytical Findings" heading)
                    continue               # otherwise a footnote/footer mid-table: skip it

                row["page"] = page_no
                rows.append(row)
                if row["label"].startswith("Sub-total"):
                    seen_subtotal = True
    return rows, problems


# ---------------------------------------------------------------
# Checks: do our numbers agree with UKAD's own totals?
# ---------------------------------------------------------------

def to_int(x):
    """Blank cell -> 0, otherwise the whole number."""
    return int(x) if x != "" else 0


def check(rows, quarter):
    """Return a list of failed checks (empty list = all passed)."""
    fails = []
    summary = ("Sub-total", "International", "Q")       # summary rows at the bottom of the table
    sports = [r for r in rows if not r["label"].startswith(summary)]
    by_label = {r["label"]: r for r in rows}

    # 1. every row: IC + OOC = Total
    for r in rows:
        if to_int(r["ic"]) + to_int(r["ooc"]) != to_int(r["total"]):
            fails.append(f"row doesn't add up: {r}")

    # 2. the sports add up to UKAD's Sub-total, column by column
    sub = next((r for r in rows if r["label"].startswith("Sub-total")), None)
    if sub is None:
        fails.append("no Sub-total row found")
    else:
        for col in ("ic", "ooc", "total"):
            ours = sum(to_int(r[col]) for r in sports)
            if ours != to_int(sub[col]):
                fails.append(f"{col}: sports add to {ours}, Sub-total says {sub[col]}")

    # 3. Sub-total + International = quarter total (e.g. "Q4 Total")
    intl = by_label.get("International")
    qtot = by_label.get(f"{quarter} Total")
    if sub and intl and qtot:
        for col in ("ic", "ooc", "total"):
            if to_int(sub[col]) + to_int(intl[col]) != to_int(qtot[col]):
                fails.append(f"{col}: Sub-total + International != {quarter} Total")
    else:
        fails.append(f"missing International or {quarter} Total row")

    return fails, len(sports)


# ---------------------------------------------------------------
# Main: every PDF in data/raw
# ---------------------------------------------------------------

for pdf_path in sorted(RAW.glob("*.pdf")):
    name = pdf_path.stem                   # e.g. "2025-26_Q4"
    fy, quarter = name.split("_")          # "2025-26", "Q4"

    rows, problems = read_pdf(pdf_path)
    if not rows:
        print(f"{name}: SKIPPED - no 'In-Competition' header (older format, handled separately)")
        continue

    # save the raw CSV: one line per table row, blanks kept as empty cells
    out_file = OUT / f"{name}.csv"
    with open(out_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["source_file", "fy", "quarter", "page", "row_order", "label", "ic", "ooc", "total"])
        for i, r in enumerate(rows, start=1):
            writer.writerow([pdf_path.name, fy, quarter, r["page"], i, r["label"], r["ic"], r["ooc"], r["total"]])

    fails, n_sports = check(rows, quarter)
    fails = problems + fails
    status = "PASS" if not fails else "FAIL"
    print(f"{name}: {status} - {n_sports} sports, {len(rows)} rows -> {out_file.relative_to(ROOT)}")
    for msg in fails:
        print("    ", msg)