import sqlite3

# 1. 誤って混入した古いオッズ行をクリア
conn = sqlite3.connect("data/keirin_ai_lab.db")
conn.execute("DELETE FROM payouts WHERE bet_type LIKE '%オッズ'")
conn.commit()
conn.close()

# 2. collector.py のオッズ取得を「2車複・3連複」専用テーブル限定に厳密化
with open("src/collector.py", "r", encoding="utf-8") as f:
    c = f.read()

old_odds_block = '''    odds_list = []
    for tbl in tables:
        if len(tbl.find_all("tr")) < 5: continue
        for r in tbl.find_all("tr"):
            tds = [re.sub(r"\\s+", "", c.get_text()) for c in r.find_all(["th", "td"])]
            if len(tds) >= 2:
                m3 = re.match(r"^(\\d=\\d=\\d)(\\d+(?:\\.\\d+)?)$", tds[1])
                if m3: odds_list.append(("3連複オッズ", m3.group(1), int(round(float(m3.group(2))*100))))
                m2 = re.match(r"^(\\d=\\d)(\\d+(?:\\.\\d+)?)$", tds[1])
                if m2: odds_list.append(("2車複オッズ", m2.group(1), int(round(float(m2.group(2))*100))))'''

new_odds_block = '''    odds_list = []
    for tbl in tables:
        if len(tbl.find_all("tr")) < 5: continue
        hdr_txt = re.sub(r"\\s+", "", tbl.get_text())
        prev_el = tbl.find_previous(["h2", "h3", "h4", "div", "p"])
        prev_txt = re.sub(r"\\s+", "", prev_el.get_text()) if prev_el else ""
        context_txt = hdr_txt[:40] + prev_txt[:40]
        if "ワイド" in context_txt or "2車単" in context_txt or "3連単" in context_txt:
            continue
        is_3f = "3連複" in context_txt
        is_2f = "2車複" in context_txt
        if not (is_3f or is_2f):
            continue
        for r in tbl.find_all("tr"):
            tds = [re.sub(r"\\s+", "", col.get_text()) for col in r.find_all(["th", "td"])]
            for cell in tds:
                if is_3f:
                    m3 = re.match(r"^([1-9]=[1-9]=[1-9])(\\d+\\.\\d+)$", cell)
                    if m3 and 1.0 <= float(m3.group(2)) < 9000:
                        odds_list.append(("3連複オッズ", m3.group(1), int(round(float(m3.group(2))*100))))
                if is_2f:
                    m2 = re.match(r"^([1-9]=[1-9])(\\d+\\.\\d+)$", cell)
                    if m2 and 1.0 <= float(m2.group(2)) < 9000:
                        odds_list.append(("2車複オッズ", m2.group(1), int(round(float(m2.group(2))*100))))'''

c = c.replace(old_odds_block, new_odds_block)
with open("src/collector.py", "w", encoding="utf-8") as f:
    f.write(c)

# 3. 本日の最新オッズ・出走表をクリーン再取得
import collector
conn = sqlite3.connect("data/keirin_ai_lab.db")
conn.execute("DELETE FROM entries WHERE race_id IN (SELECT race_id FROM races WHERE race_date='2026-12-17') AND finish_rank IS NULL")
conn.commit()
conn.close()
collector.collect_upcoming_races(100)
print("オッズ取得ロジックの厳密化＆本日オッズのクリーン再取得完了！")
