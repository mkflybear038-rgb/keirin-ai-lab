import sqlite3
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
import collector

JST = timezone(timedelta(hours=9))
today_str = datetime.now(JST).strftime("%Y-%m-%d")

conn = sqlite3.connect("data/keirin_ai_lab.db")
today_urls = [r[0] for r in conn.execute("SELECT source_url FROM races WHERE race_date=?", (today_str,)).fetchall()]
print(f"本日({today_str}) 全{len(today_urls)}レースの終了済み結果を確認中...")

with ThreadPoolExecutor(max_workers=4) as pool:
    res_dn = [x for x in pool.map(collector.fetch_and_parse_worker, [(u, False) for u in today_urls]) if x is not None]

updated = collector.save_parsed_batch(res_dn, conn)
summary = conn.execute("""
    SELECT velodrome_name, COUNT(*),
           SUM(CASE WHEN race_id IN (SELECT DISTINCT race_id FROM entries WHERE finish_rank IS NOT NULL) THEN 1 ELSE 0 END)
    FROM races WHERE race_date=? GROUP BY velodrome_name
""", (today_str,)).fetchall()
conn.close()

print(f"\n=== 12:14時点 最新同期完了（新たに結果確定したレース: {updated}件） ===")
for vn, tot, done in summary:
    print(f" ・{vn}競輪: 全{tot}レース（🏁終了済み {done}R / 🚴発走前 {tot-done}R）")
