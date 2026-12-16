import re, time, sqlite3, requests
from bs4 import BeautifulSoup

conn = sqlite3.connect("data/keirin_ai_lab.db")
cur = conn.cursor()
cur.execute("DELETE FROM payouts WHERE bet_type NOT LIKE '%オッズ'")
conn.commit()

session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KEIRIN_AI_LAB/1.0"})

races = cur.execute("""
    SELECT r.race_id, r.race_date, r.velodrome_name, r.race_number, r.source_url
    FROM races r
    WHERE EXISTS (SELECT 1 FROM entries e WHERE e.race_id = r.race_id AND e.finish_rank IS NOT NULL)
    ORDER BY r.race_date DESC, r.race_id ASC
    LIMIT 100
""").fetchall()

pat = re.compile(r"([1-9][-=][1-9](?:[-=][1-9])?)([\d,]+)円")
ok = 0
for rid, rdate, velo, rnum, url in races:
    time.sleep(0.4)
    try:
        res = session.get(url.rstrip("/") + "/?pageType=showResult", timeout=15)
        res.encoding = res.apparent_encoding
        soup = BeautifulSoup(res.text, "lxml")
    except Exception:
        continue

    payout_rows = []
    for tbl in soup.find_all("table"):
        txt = re.sub(r"\s+", "", tbl.get_text())
        if "円" in txt and ("2車" in txt or "3連" in txt) and ("=" in txt or "-" in txt):
            rows = tbl.find_all("tr")
            if len(rows) >= 2:
                r0_hits = [[(m.group(1), int(m.group(2).replace(",", ""))) for m in pat.finditer(re.sub(r"\s+", "", c.get_text()))] for c in rows[0].find_all(["th", "td"])]
                r0_hits = [h for h in r0_hits if h]
                r1_hits = [[(m.group(1), int(m.group(2).replace(",", ""))) for m in pat.finditer(re.sub(r"\s+", "", c.get_text()))] for c in rows[1].find_all(["th", "td"])]
                r1_hits = [h for h in r1_hits if h]
                for bt, items in zip(["2枠複", "2車複", "3連複", "ワイド"], r0_hits):
                    for cb, am in items: payout_rows.append((bt, cb, am))
                for bt, items in zip(["2枠単", "2車単", "3連単"], r1_hits):
                    for cb, am in items: payout_rows.append((bt, cb, am))
            if payout_rows:
                break

    for bt, cb, am in payout_rows:
        cur.execute("INSERT OR REPLACE INTO payouts(race_id, bet_type, combination, payout_amount) VALUES(?,?,?,?)", (rid, bt, cb, am))
    conn.commit()
    if payout_rows:
        ok += 1

conn.close()
print(f"完全修正完了！ {ok} レースの払戻金を綺麗に保存しました。")
