"""
Download UKAD's quarterly testing reports into data/raw.

Put this file in src/ and run it from anywhere:
    python src/download_data.py

It also writes data/raw/sources.csv (file, quarter, URL, download date, size),
which is what goes in the README sources table.
"""

import csv
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

# (file name, quarter label, URL)
REPORTS = [
    ("2024-25_Q1.pdf", "Q1 2024/25 (Apr-Jun 2024)",
     "https://www.ukad.org.uk/sites/default/files/2024-08/2024%2025%20Q1%20Quarterly%20Report.pdf"),
    ("2024-25_Q2.pdf", "Q2 2024/25 (Jul-Sep 2024)",
     "https://network.ukad.org.uk/sites/default/files/2024-12/2024%2025%20Q2%20Quarterly%20Report.pdf"),
    ("2024-25_Q3.pdf", "Q3 2024/25 (Oct-Dec 2024)",
     "https://www.ukad.org.uk/sites/default/files/2025-02/2024%2025%20Q3%20Quarterly%20Report.pdf"),
    ("2024-25_Q4.pdf", "Q4 2024/25 (Jan-Mar 2025)",
     "https://www.ukad.org.uk/sites/default/files/2025-06/Quarter%204%20%28January%20-%20March%29%202024-25.pdf"),
    ("2025-26_Q1.pdf", "Q1 2025/26 (Apr-Jun 2025)",
     "https://www.ukad.org.uk/sites/default/files/2025-09/Q1%20Testing%20Report%2025_26.pdf"),
    ("2025-26_Q2.pdf", "Q2 2025/26 (Jul-Sep 2025)",
     "https://www.ukad.org.uk/sites/default/files/2025-12/2526%20Q2%20Qly%20Report%20for%20Website%20-%20accessible.pdf"),
    ("2025-26_Q3.pdf", "Q3 2025/26 (Oct-Dec 2025)",
     "https://www.ukad.org.uk/sites/default/files/2026-02/Quarter%20three%20testing%20report.pdf"),
    ("2025-26_Q4.pdf", "Q4 2025/26 (Jan-Mar 2026)",
     "https://www.ukad.org.uk/sites/default/files/2026-06/Quarter%204%20%28January%20-%20March%29%20-%202025-26_1.pdf"),
    ("2026-27_Q1.pdf", "Q1 2026/27 (Apr-Jun 2026)",
     "https://www.ukad.org.uk/sites/default/files/2026-08/Q1%20202627%20UKAD%20Testing%20Report.pdf"),
]

HEADERS = {"User-Agent": "Mozilla/5.0 (portfolio project; UKAD public testing data)"}


def alternate_url(url: str) -> str:
    """The same file is usually served on both www. and network. subdomains."""
    if "://network.ukad.org.uk" in url:
        return url.replace("://network.ukad.org.uk", "://www.ukad.org.uk")
    return url.replace("://www.ukad.org.uk", "://network.ukad.org.uk")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def download(name: str, url: str) -> tuple[str, int]:
    """Return (URL actually used, bytes). Raises if neither URL gives a PDF."""
    for candidate in (url, alternate_url(url)):
        try:
            data = fetch(candidate)
        except Exception as err:
            print(f"   failed {candidate}: {err}")
            continue
        if not data.startswith(b"%PDF"):
            print(f"   not a PDF at {candidate} (probably an error page)")
            continue
        (RAW_DIR / name).write_bytes(data)
        return candidate, len(data)
    raise RuntimeError(f"could not download {name}")


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = RAW_DIR / "sources.csv"

    # Keep earlier download dates for files already on disk.
    previous = {}
    if manifest.exists():
        with manifest.open(newline="") as f:
            previous = {row["file"]: row for row in csv.DictReader(f)}

    rows, failed = [], []
    for name, quarter, url in REPORTS:
        path = RAW_DIR / name
        if path.exists() and name in previous:
            print(f"skip  {name} (already downloaded {previous[name]['downloaded_utc']})")
            rows.append(previous[name])
            continue
        print(f"get   {name}")
        try:
            used_url, size = download(name, url)
        except RuntimeError as err:
            print(f"   {err}")
            failed.append(name)
            continue
        rows.append({
            "file": name,
            "quarter": quarter,
            "url": used_url,
            "downloaded_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "bytes": size,
        })
        time.sleep(1)  # be polite to UKAD's server

    with manifest.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["file", "quarter", "url", "downloaded_utc", "bytes"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n{len(rows)} of {len(REPORTS)} files in {RAW_DIR}")
    print(f"manifest: {manifest}")
    if failed:
        print("download these by hand from https://www.ukad.org.uk/information-request:")
        for name in failed:
            print(f"   {name}")


if __name__ == "__main__":
    main()
