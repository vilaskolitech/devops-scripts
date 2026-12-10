#!/usr/bin/env python3
"""Application Health Checker: reports UP or DOWN based on HTTP status codes.

Usage:
    python3 health_checker.py https://example.com
    python3 health_checker.py https://example.com https://httpbin.org/status/500
    python3 health_checker.py --file urls.txt --log health.log
    python3 health_checker.py https://example.com --watch 30   # repeat every 30 s

Rules:
    2xx and 3xx            -> UP
    4xx and 5xx            -> DOWN (server answered, but not working correctly)
    timeout / no connection -> DOWN
Exit code is 0 when every URL is UP and 1 if any is DOWN, so it works in CI too.
"""
import argparse
import datetime
import socket
import sys
import time
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Don't follow redirects, so a 301/302 is reported as the app's own answer."""
    def redirect_request(self, *args, **kwargs):
        return None


def check(url, timeout):
    opener = urllib.request.build_opener(NoRedirect)
    start = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "health-checker/1.0"})
    except ValueError:
        return "DOWN", None, "invalid URL (use http:// or https://)", 0.0
    try:
        with opener.open(req, timeout=timeout) as resp:
            code = resp.status
            reason = resp.reason
    except urllib.error.HTTPError as e:      # server replied with 3xx/4xx/5xx
        code, reason = e.code, e.reason
    except (urllib.error.URLError, socket.timeout, ConnectionError, OSError) as e:
        why = getattr(e, "reason", e)
        return "DOWN", None, f"no response ({why})", time.time() - start
    elapsed = time.time() - start
    status = "UP" if 200 <= code < 400 else "DOWN"
    return status, code, reason, elapsed


def run_once(urls, timeout, logfile):
    all_up = True
    for url in urls:
        if "://" not in url:          # be forgiving: example.com -> https://example.com
            url = "https://" + url
        status, code, detail, secs = check(url, timeout)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        code_txt = code if code is not None else "-"
        line = f"{stamp} | {status:<4} | HTTP {code_txt} | {secs:.2f}s | {url} | {detail}"
        print(line)
        if logfile:
            with open(logfile, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        if status == "DOWN":
            all_up = False
    return all_up


def main():
    p = argparse.ArgumentParser(description="Check if applications are UP or DOWN.")
    p.add_argument("urls", nargs="*", help="one or more URLs, e.g. https://example.com")
    p.add_argument("--file", help="text file with one URL per line")
    p.add_argument("--timeout", type=float, default=5, help="seconds to wait (default 5)")
    p.add_argument("--log", help="append results to this log file")
    p.add_argument("--watch", type=int, metavar="SECONDS", help="repeat every N seconds")
    args = p.parse_args()

    urls = list(args.urls)
    if args.file:
        with open(args.file, encoding="utf-8") as f:
            urls += [u.strip() for u in f if u.strip() and not u.startswith("#")]
    if not urls:
        p.error("give at least one URL or use --file")

    if args.watch:
        try:
            while True:
                run_once(urls, args.timeout, args.log)
                time.sleep(args.watch)
        except KeyboardInterrupt:
            print("\nStopped.")
            return
    sys.exit(0 if run_once(urls, args.timeout, args.log) else 1)


if __name__ == "__main__":
    main()
