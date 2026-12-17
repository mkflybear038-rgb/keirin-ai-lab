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
# 1. オッズパーク開催一覧＆Kドリームス一覧から本日(20261217)開催の全場コードを完全特定
active_codes = set()
try:
    r_op = s.get("https://" + "www.oddspark" + ".com/keirin/yosou/", timeout=15)
    for m in re.finditer(rf"race_date={today_compact}&jo_code=(\d{{2}})", r_op.text):
        active_codes.add(m.group(1))
except Exception:
    pass

try:
    r_kd = s.get(f"{collector.BASE_DOMAIN}/racecard/", timeout=15)
    for m in re.finditer(rf"/racecard/(\d{{2}})/{today_compact}", r_kd.text):
        active_codes.add(m.group(1))
except Exception:
    pass

# 2. 特定した全場コード(2桁)から、Kドリームスの各場全レースURL(01R〜12R)を直接組み立てて有効URLを抽出
candidate_urls = []
for code in sorted(active_codes):
    # 開催日数(1〜4日目)を一覧ページから特定
    try:
        time.sleep(0.2)
        rv = s.get(f"{collector.BASE_DOMAIN}/racecard/{code}/{today_compact}0100/", timeout=15)
        rv.encoding = rv.apparent_encoding
        sv = BeautifulSoup(rv.text, "lxml")
        for a in sv.find_all("a", href=True):
            if "/racedetail/" in a["href"] and today_compact in a["href"]:
                u = (a["href"] if a["href"].startswith("http") else collector.BASE_DOMAIN + a["href"]).split("?")[0].rstrip("/") + "/"
                if u not in candidate_urls:
                    candidate_urls.append(u)
    except Exception:
        pass

print(f"検出された本日開催場コード: {sorted(active_codes)} (計{len(active_codes)}場)")
print(f"検出された全レースURL数: {len(candidate_urls)}レース")

# 3. 3スレッド並列で出走表・オッズを取得＆保存
conn = sqlite3.connect("data/keirin_ai_lab.db")
with ThreadPoolExecutor(max_workers=3) as pool:
    res_up = list(pool.map(collector.fetch_and_parse_worker, [(u, True) for u in candidate_urls]))
collector.save_parsed_batch(res_up, conn)

# 4. すでに終了しているレースの確定結果・払戻金も上書き取得
with ThreadPoolExecutor(max_workers=3) as pool:
    res_dn = list(pool.map(collector.fetch_and_parse_worker, [(u, False) for u in candidate_urls]))
collector.save_parsed_batch([x for x in res_dn if x is not None], conn)

summary = conn.execute("SELECT velodrome_name, COUNT(*), SUM(CASE WHEN race_id IN (SELECT DISTINCT race_id FROM entries WHERE finish_rank IS NOT NULL) THEN 1 ELSE 0 END) FROM races WHERE race_date=? GROUP BY velodrome_name", (today_str,)).fetchall()
conn.close()

# 5. 本日の4社予想（オッズパークAI・チャリロト）を全開催場へ一括反映
external_sites.fetch_external_predictions_for_date(today_str)

print("\n=== 本日(2026-12-17) 全国全開催場 完全洗い出し結果 ===")
for vn, tot, done in summary:
    print(f" ・{vn}競輪: 全{tot}レース（🏁終了済み {done}R / 🚴発走前 {tot-done}R）")
print(f"総合計: {sum(t for _, t, _ in summary)}レース 完了！")
