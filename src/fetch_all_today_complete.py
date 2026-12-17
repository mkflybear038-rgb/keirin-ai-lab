import re, time, sqlite3
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
import collector, external_sites

JST = timezone(timedelta(hours=9))
today_dt = datetime.now(JST)
today_str = today_dt.strftime("%Y-%m-%d")
today_compact = today_dt.strftime("%Y%m%d")

s = collector.make_session()
base_url = f"{collector.BASE_DOMAIN}/racecard/{today_dt.strftime('%Y/%m/%d')}/"
r = s.get(base_url, timeout=15)
r.encoding = r.apparent_encoding
soup = BeautifulSoup(r.text, "lxml")

# 1. 本日開催される全競輪場の開催一覧URLと直接レースURLをすべて収集
venue_urls = set()
race_urls = set()

for a in soup.find_all("a", href=True):
    h = a["href"]
    full_u = (h if h.startswith("http") else collector.BASE_DOMAIN + h).split("?")[0].rstrip("/") + "/"
    if "/racedetail/" in full_u and today_compact in full_u:
        race_urls.add(full_u)
    elif "/racecard/" in full_u and today_compact in full_u and full_u != base_url:
        venue_urls.add(full_u)

# 2. 各競輪場ごとのページ（ナイター・ミッドナイト含む）から1R〜最終Rまでの全レースURLを展開
for vu in sorted(venue_urls):
    try:
        time.sleep(0.2)
        rv = s.get(vu, timeout=15)
        rv.encoding = rv.apparent_encoding
        sv = BeautifulSoup(rv.text, "lxml")
        for a in sv.find_all("a", href=True):
            h = a["href"]
            if "/racedetail/" in h and today_compact in h:
                full_u = (h if h.startswith("http") else collector.BASE_DOMAIN + h).split("?")[0].rstrip("/") + "/"
                race_urls.add(full_u)
    except Exception:
        pass

all_today_urls = sorted(race_urls)
print(f"本日({today_str})の全国開催場数: {len(venue_urls)}場 / 全レース検出数: {len(all_today_urls)}レース")

# 3. 3スレッド並列で全レース（出走表＋オッズ）を取得・保存
conn = sqlite3.connect("data/keirin_ai_lab.db")
with ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(collector.fetch_and_parse_worker, [(u, True) for u in all_today_urls]))
saved = collector.save_parsed_batch(results, conn)

# 4. すでに終了済みのレースは確定結果・払戻金を上書き反映
with ThreadPoolExecutor(max_workers=3) as pool:
    res_done = list(pool.map(collector.fetch_and_parse_worker, [(u, False) for u in all_today_urls]))
collector.save_parsed_batch([x for x in res_done if x is not None], conn)

# 開催場ごとの取得レース数を表示
summary = conn.execute("SELECT velodrome_name, COUNT(*) FROM races WHERE race_date=? GROUP BY velodrome_name", (today_str,)).fetchall()
conn.close()

# 5. 本日の4社予想（オッズパークAI・チャリロト）を全レースへ再紐づけ
external_sites.fetch_external_predictions_for_date(today_str)

print("\n=== 本日(2026-12-17) 競輪場別 取得レース数 ===")
for vn, cnt in summary:
    print(f" ・{vn}競輪: {cnt}レース")
print(f"合計: {sum(c for _, c in summary)}レース 完了！")
