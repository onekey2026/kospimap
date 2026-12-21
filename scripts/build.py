"""kospimap 주간 빌드 스크립트.

stocks.json 의 종목마다 최근 약 1년치 일봉 종가(수정주가)를 받아
기간별 등락률(1일~1년)과 20일 단순이동평균을 계산하고,
template.html 에 채워 index.html 을 만든다.

데이터: 네이버 금융 일봉 차트(1차) → 실패 시 Yahoo Finance(2차).
"""
import json
import re
import sys
import time
import datetime as dt
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
STOCKS = json.loads((ROOT / "stocks.json").read_text(encoding="utf-8"))
TEMPLATE = (ROOT / "template.html").read_text(encoding="utf-8")
OUT = ROOT / "index.html"

UA = {"User-Agent": "Mozilla/5.0 (kospimap weekly build)"}
WEEKDAY = "월화수목금토일"
PERIODS = ["1일", "1주", "1개월", "3개월", "6개월", "1년"]
MONTHS = {"1개월": 1, "3개월": 3, "6개월": 6, "1년": 12}


def fetch_naver(code: str):
    url = ("https://fchart.stock.naver.com/sise.nhn"
           f"?symbol={code}&timeframe=day&count=300&requestType=0")
    r = requests.get(url, headers=UA, timeout=20)
    r.raise_for_status()
    rows = []
    for item in re.findall(r'<item data="([^"]+)"', r.text):
        d, _o, _h, _l, c, _v = item.split("|")
        rows.append((dt.datetime.strptime(d, "%Y%m%d").date(), float(c)))
    return rows


def fetch_yahoo(code: str):
    rows = []
    for suffix in (".KS", ".KQ"):
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{code}{suffix}"
               "?range=14mo&interval=1d")
        r = requests.get(url, headers=UA, timeout=20)
        if r.status_code != 200:
            continue
        res = r.json()["chart"]["result"]
        if not res:
            continue
        ts = res[0]["timestamp"]
        cl = res[0]["indicators"]["quote"][0]["close"]
        kst = dt.timezone(dt.timedelta(hours=9))
        rows = [(dt.datetime.fromtimestamp(t, kst).date(), float(c))
                for t, c in zip(ts, cl) if c is not None]
        if rows:
            break
    return rows


def fetch(code: str):
    for fn in (fetch_naver, fetch_yahoo):
        try:
            rows = fn(code)
            if len(rows) >= 200:
                return sorted(rows), fn.__name__
        except Exception as e:  # noqa: BLE001
            print(f"  {code} {fn.__name__} 실패: {e}", file=sys.stderr)
    raise RuntimeError(f"{code}: 데이터를 받지 못함")


def months_ago(d: dt.date, n: int) -> dt.date:
    y, m = d.year, d.month - n
    while m <= 0:
        m += 12
        y -= 1
    for day in range(d.day, 0, -1):
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue
    raise ValueError(d)


def close_on_or_before(rows, target: dt.date):
    best = None
    for d, c in rows:
        if d <= target:
            best = c
        else:
            break
    return best


def pct(a, b):
    return round((a / b - 1) * 100, 2)


def main():
    stocks_js, ma20 = [], {}
    asof_dates = []
    prev_sector = None
    for s in STOCKS:
        rows, src = fetch(s["code"])
        last_d, price = rows[-1]
        asof_dates.append(last_d)
        closes = [c for _, c in rows]
        chg = {
            "1일": pct(price, closes[-2]),
            "1주": pct(price, closes[-6]),
        }
        for label, n in MONTHS.items():
            base = close_on_or_before(rows, months_ago(last_d, n))
            chg[label] = pct(price, base) if base else 0.0
        ma = sum(closes[-20:]) / 20
        ma20[s["code"]] = [round(ma), pct(price, ma)]
        line = ('{code:"%s",name:"%s",sector:"%s",price:%d,chg:%s}' % (
            s["code"], s["name"], s["sector"], round(price),
            json.dumps({p: chg[p] for p in PERIODS}, ensure_ascii=False)))
        if prev_sector is not None and s["sector"] != prev_sector:
            stocks_js.append("")
        prev_sector = s["sector"]
        stocks_js.append(line + ",")
        print(f"{s['code']} {s['name']}: {price:,.0f} ({last_d}, {src})")
        time.sleep(0.3)

    # 기준일: 가장 많은 종목의 마지막 거래일
    asof = max(set(asof_dates), key=asof_dates.count)
    stale = [s["name"] for s, d in zip(STOCKS, asof_dates) if d != asof]
    if stale:
        print("기준일과 다른 종목(거래정지 등): " + ", ".join(stale), file=sys.stderr)

    sectors = len({s["sector"] for s in STOCKS})
    md = f"{asof.month}/{asof.day}"
    asof_text = (f"기준일 {asof.isoformat()} ({WEEKDAY[asof.weekday()]}) · "
                 "수정주가 기준(액면분할·무상증자 반영) · 매주 금요일 저녁 자동 업데이트")

    html = TEMPLATE
    html = html.replace("/*__STOCKS__*/", "const STOCKS = [\n" + "\n".join(stocks_js) + "\n];")
    html = html.replace("/*__MA20__*/", "const MA20 = " + json.dumps(ma20, ensure_ascii=False, separators=(",", ":")) + ";")
    html = html.replace("/*__MA_DATE__*/", f'const MA_DATE = "{md}";')
    html = html.replace("__ASOF__", asof_text)
    html = html.replace("__MA_LABEL__", md)
    html = html.replace("__COUNT__", f"{len(STOCKS)}종목 · {sectors}개 섹터")
    OUT.write_text(html, encoding="utf-8")
    print(f"index.html 생성 완료: 기준일 {asof}")


if __name__ == "__main__":
    main()
