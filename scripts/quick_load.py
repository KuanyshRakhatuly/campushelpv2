"""Быстрый нагрузочный замер без k6 (если k6 не установлен): стандартная библиотека Python.

python scripts/quick_load.py --base http://127.0.0.1:8000 --users 50 --requests 1000
Выводит p50/p95/p99 и долю ошибок. Это замер на конкретной машине, а не на продакшен-стенде.
"""

import argparse
import http.cookiejar
import re
import statistics
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

PAGES = ["/", "/tickets/", "/kb/", "/community/", "/tickets/services/"]


def login(base, user, password):
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    html = opener.open(f"{base}/accounts/login/").read().decode()
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html).group(1)
    data = urllib.parse.urlencode({"username": user, "password": password, "csrfmiddlewaretoken": token}).encode()
    req = urllib.request.Request(f"{base}/accounts/login/", data=data, headers={"Referer": f"{base}/accounts/login/"})
    opener.open(req)
    return opener


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--users", type=int, default=50)
    ap.add_argument("--requests", type=int, default=1000)
    ap.add_argument("--user", default="student")
    ap.add_argument("--password", default="campus-demo-2026")
    args = ap.parse_args()

    openers = [login(args.base, args.user, args.password) for _ in range(min(args.users, 10))]
    latencies, errors = [], 0

    def hit(i):
        opener = openers[i % len(openers)]
        start = time.perf_counter()
        try:
            with opener.open(args.base + PAGES[i % len(PAGES)], timeout=10) as r:
                r.read()
                ok = r.status == 200
        except Exception:  # noqa: BLE001
            ok = False
        return (time.perf_counter() - start) * 1000, ok

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        for ms, ok in pool.map(hit, range(args.requests)):
            latencies.append(ms)
            errors += not ok
    total = time.perf_counter() - t0
    q = statistics.quantiles(latencies, n=100)
    print(f"requests={args.requests} concurrency={args.users} duration={total:.1f}s rps={args.requests / total:.0f}")
    print(f"p50={q[49]:.0f}ms p95={q[94]:.0f}ms p99={q[98]:.0f}ms errors={errors} ({100 * errors / args.requests:.2f}%)")


if __name__ == "__main__":
    main()
