#!/usr/bin/env python3
"""Log File Analyzer for Apache / Nginx access logs (combined or common format).

Usage:
    python3 log_analyzer.py access.log
    python3 log_analyzer.py access.log --top 5 --output report.txt
"""
import argparse
import re
import sys
from collections import Counter

# 1.2.3.4 - - [10/Oct/2026:13:55:36 +0000] "GET /index.html HTTP/1.1" 200 2326 ...
LOG_PATTERN = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] '
    r'"(?P<method>[A-Z]+) (?P<path>\S+)[^"]*" (?P<status>\d{3}) (?P<size>\S+)'
)


def analyze(path):
    ips, pages, statuses, not_found = Counter(), Counter(), Counter(), Counter()
    total = bad_lines = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            m = LOG_PATTERN.match(line)
            if not m:
                bad_lines += 1
                continue
            total += 1
            page = m.group("path").split("?")[0]  # ignore query string
            ips[m.group("ip")] += 1
            pages[page] += 1
            statuses[m.group("status")] += 1
            if m.group("status") == "404":
                not_found[page] += 1
    return total, bad_lines, ips, pages, statuses, not_found


def build_report(path, top):
    total, bad, ips, pages, statuses, not_found = analyze(path)
    out = []
    out.append("=" * 52)
    out.append(f" LOG ANALYSIS REPORT: {path}")
    out.append("=" * 52)
    out.append(f"Total requests analysed : {total}")
    out.append(f"Lines skipped (unparsed): {bad}")
    out.append(f"Total 404 errors        : {statuses.get('404', 0)}")
    out.append("")
    out.append("Responses by status code:")
    for code, n in sorted(statuses.items()):
        out.append(f"  {code}: {n}")
    out.append("")
    out.append(f"Top {top} most requested pages:")
    for page, n in pages.most_common(top):
        out.append(f"  {n:>6}  {page}")
    out.append("")
    out.append(f"Top {top} IP addresses by requests:")
    for ip, n in ips.most_common(top):
        out.append(f"  {n:>6}  {ip}")
    out.append("")
    out.append(f"Top {top} pages causing 404 errors:")
    if not_found:
        for page, n in not_found.most_common(top):
            out.append(f"  {n:>6}  {page}")
    else:
        out.append("  (none)")
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description="Analyse an Apache/Nginx access log.")
    p.add_argument("logfile", help="path to the access log")
    p.add_argument("--top", type=int, default=5, help="how many items per list (default 5)")
    p.add_argument("--output", help="also save the report to this file")
    args = p.parse_args()
    try:
        report = build_report(args.logfile, args.top)
    except FileNotFoundError:
        sys.exit(f"Error: file not found: {args.logfile}")
    print(report)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        print(f"\nReport saved to {args.output}")


if __name__ == "__main__":
    main()
