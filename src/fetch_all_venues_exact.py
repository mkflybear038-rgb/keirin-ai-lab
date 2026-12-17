import re, time, sqlite3
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
import collector, external_sites

JST = timezone(timedelta(hours=9))
today_dt = datetime.now(JST)
today_str = today_dt.strftime("%Y-%m-%d")

s = collector.make_session()
base_u = f"{collector.BASE_DOMAIN}/racecard/{today_dt.strftime('%Y/%m/%d')}/"
r = s.get(base_u, timeout=15)
r.encoding = r.apparent_encoding
soup = BeautifulSoup(r.text, "lxml")

# 1. /racecard/2026/12/17/ にある全開催場リンク(/racecard/2桁/12桁/)を初日・2日目・3日目問わず全て取得
venue_urls = set()
race_urls = set()
for a in soup.find_all("a", href=True):
    fu = (a["href"] if a["href"].startswith("http") else collector.BASE_DOMAIN + a["href"]).split("?")[0].rstrip("/") + "/"
    if re.search(r"/racecard/\d{2}/\d{12}/$", fu):
        venue_urls.add(fu)
    elif re.search(r"/racedetail/\d{16}/$", fu):
        race_urls.add(fu)

# 2. 各開催場ページから1R〜最終Rまでの全レースURLを展開
for vu in sorted(venue_urls):
    try:
        time.sleep(0.2)
        rv = s.get(vu, timeout=15)
        rv.encoding = rv.apparent_encoding
        sv = BeautifulSoup(rv.text, "lxml")
        for a in sv.find_all("a", href=True):
            fu = (a["href"] if a["href"].startswith("http") else collector.BASE_DOMAIN + a["href"]).split("?")[0].rstrip("/") + "/"
            if re.search(r"/racedetail/\d{16}/$", fu):
                race_urls.add(fu)
    except Exception:
        pass

print(f"検出された開催場ページ数: {len(venue_urls)}場 / 候補レースURL数: {len(race_urls)}件")

# 3. 並列取得し、ページタイトル日付が本日(2026-12-17)のものだけを正確に保存
conn = sqlite3.connect("data/keirin_ai_lab.db")
with ThreadPoolExecutor(max_workers=3) as pool:
    res_up = [x for x in pool.map(collector.fetch_and_parse_worker, [(u, True) for u in sorted(race_urls)]) if x and x[1] == today_str]
collector.save_parsed_batch(res_up, conn)

today_valid_urls = [x[0] for x in res_up]
with ThreadPoolExecutor(max_workers=3) as pool:
    res_dn = [x for x in pool.map(collector.fetch_and_parse_worker, [(u, False) for u in today_valid_urls]) if x and x[1] == today_str]
collector.save_parsed_batch(res_dn, conn)

summary = conn.execute("SELECT velodrome_name, COUNT(*), SUM(CASE WHEN race_id IN (SELECT DISTINCT race_id FROM entries WHERE finish_rank IS NOT NULL) THEN 1 ELSE 0 END) FROM races WHERE race_date=? GROUP BY velodrome_name", (today_str,)).fetchall()
conn.close()

# 4. 本日の4社予想（オッズパークAI・チャリロト）を全開催場へ一括反映
external_sites.fetch_external_predictions_for_date(today_str)

# 5. collector.py の更新ボタンも同じ2日目・3日目対応ロジックに修正
with open("src/collector.py", "r", encoding="utf-8") as f:
    c_code = f.read()
c_code = c_code.replace('if "/racedetail/" in fu and d_compact in fu:', 'if re.search(r"/racedetail/\\d{16}/$", fu):')
c_code = c_code.replace('elif "/racecard/" in fu and d_compact in fu and fu != base_u:', 'elif re.search(r"/racecard/\\d{2}/\\d{12}/$", fu):')
c_code = c_code.replace('if "/racedetail/" in a["href"] and d_compact in a["href"]:', 'if re.search(r"/racedetail/\\d{16}/$", a["href"].split("?")[0].rstrip("/") + "/"):')
with open("src/collector.py", "w", encoding="utf-8") as f:
    f.write(c_code)

print("\n=== 本日(2026-12-17) 全国全開催場 完全取得結果 ===")
for vn, tot, done in summary:
    print(f" ・{vn}競輪: 全{tot}レース（🏁終了済み {done}R / 🚴発走前 {tot-done}R）")
print(f"総合計: {sum(t for _, t, _ in summary)}レース 完了！")
