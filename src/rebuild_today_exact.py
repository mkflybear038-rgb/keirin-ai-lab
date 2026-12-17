import re, sqlite3
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
import collector, external_sites

JST = timezone(timedelta(hours=9))
today_str = datetime.now(JST).strftime("%Y-%m-%d")
today_url_part = datetime.now(JST).strftime("%Y%m%d")

# 1. 本日分の既存不整合データをクリーンアップ
conn = sqlite3.connect("data/keirin_ai_lab.db")
cur = conn.cursor()
cur.execute("DELETE FROM payouts WHERE race_id IN (SELECT race_id FROM races WHERE race_date=?)", (today_str,))
cur.execute("DELETE FROM entries WHERE race_id IN (SELECT race_id FROM races WHERE race_date=?)", (today_str,))
cur.execute("DELETE FROM races WHERE race_date=?", (today_str,))
conn.commit()

# 2. 本日(2026/12/17)の開催一覧から、URLに今日の日付(20261217)を含む純粋な本日の全レースURLだけを抽出
s = collector.make_session()
r = s.get(f"{collector.BASE_DOMAIN}/racecard/{datetime.now(JST).strftime('%Y/%m/%d')}/", timeout=15)
r.encoding = r.apparent_encoding
soup = BeautifulSoup(r.text, "lxml")

today_urls = []
for a in soup.find_all("a", href=True):
    h = a["href"]
    if "/racedetail/" in h and today_url_part in h:
        full_u = (h if h.startswith("http") else collector.BASE_DOMAIN + h).split("?")[0].rstrip("/") + "/"
        if full_u not in today_urls:
            today_urls.append(full_u)

print(f"本日({today_str})の正規レースURL検出数: {len(today_urls)}レース")

# 3. 3スレッド並列で本日の全レースを取得・保存
with ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(collector.fetch_and_parse_worker, [(u, True) for u in today_urls]))
saved = collector.save_parsed_batch(results, conn)

# 4. すでに終了済みの午前レースの結果・払戻金も上書き反映
with ThreadPoolExecutor(max_workers=3) as pool:
    res_done = list(pool.map(collector.fetch_and_parse_worker, [(u, False) for u in today_urls]))
collector.save_parsed_batch([x for x in res_done if x is not None], conn)
conn.close()

# 5. 本日の4社予想（オッズパークAI・チャリロト）を再紐づけ
external_sites.fetch_external_predictions_for_date(today_str)
print(f"本日({today_str})の正規レース再構築完了！ 合計: {saved}レース")
