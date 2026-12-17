with open("src/collector.py", "r", encoding="utf-8") as f:
    c = f.read()

old_pr = '''    name = re.sub(r"(北海道|青\\s*森|岩\\s*手|宮\\s*城|秋\\s*田|山\\s*形|福\\s*島|茨\\s*城|栃\\s*木|群\\s*馬|埼\\s*玉|千\\s*葉|東\\s*京|神奈川|新\\s*潟|富\\s*山|石\\s*川|福\\s*井|山\\s*梨|長\\s*野|岐\\s*阜|静\\s*岡|愛\\s*知|三\\s*重|滋\\s*賀|京\\s*都|大\\s*阪|兵\\s*庫|奈\\s*良|和歌山|鳥\\s*取|島\\s*根|岡\\s*山|広\\s*島|山\\s*口|徳\\s*島|香\\s*川|愛\\s*媛|高\\s*知|福\\s*岡|佐\\s*賀|長\\s*崎|熊\\s*本|大\\s*分|宮\\s*崎|鹿児島|沖\\s*縄)$", "", pre).strip()
    return name, age'''

new_pr = '''    pm = re.search(r"(北海道|青\\s*森|岩\\s*手|宮\\s*城|秋\\s*田|山\\s*形|福\\s*島|茨\\s*城|栃\\s*木|群\\s*馬|埼\\s*玉|千\\s*葉|東\\s*京|神奈川|新\\s*潟|富\\s*山|石\\s*川|福\\s*井|山\\s*梨|長\\s*野|岐\\s*阜|静\\s*岡|愛\\s*知|三\\s*重|滋\\s*賀|京\\s*都|大\\s*阪|兵\\s*庫|奈\\s*良|和歌山|鳥\\s*取|島\\s*根|岡\\s*山|広\\s*島|山\\s*口|徳\\s*島|香\\s*川|愛\\s*媛|高\\s*知|福\\s*岡|佐\\s*賀|長\\s*崎|熊\\s*本|大\\s*分|宮\\s*崎|鹿児島|沖\\s*縄)$", pre)
    pref = re.sub(r"\\s+", "", pm.group(1)) if pm else ""
    name = pre[:pm.start()].strip() if pm else pre.strip()
    return name, age, pref'''

c = c.replace(old_pr, new_pr).replace("rname, age = parse_rider(cols[ni])", "rname, age, pref = parse_rider(cols[ni])").replace('rem = f"印:{mark_sym},', 'rem = f"印:{mark_sym},府県:{pref},')
with open("src/collector.py", "w", encoding="utf-8") as f:
    f.write(c)

with open("src/external_sites.py", "r", encoding="utf-8") as f:
    e = f.read()

e = e.replace('op_data[r_idx]["cars"][cn] = (tds[4] or "-", tds[5] or "-", tds[6] or "-")', 'op_data[r_idx]["cars"][cn] = (tds[4] or "-", tds[5] or "-", tds[6] or "-", tds[3] or "")')
e = e.replace('base_rem = re.sub(r",OP印:[^,]*|,OP回:[^,]*|,OP穴:[^,]*|,OP星:[^,]*|,CH印:[^,]*", "", rem or "")', 'base_rem = re.sub(r",府県:[^,]*|,OP印:[^,]*|,OP回:[^,]*|,OP穴:[^,]*|,OP星:[^,]*|,CH印:[^,]*", "", rem or "")')
e = e.replace('t_mk, k_mk, a_mk = op_info["cars"].get(cn, ("-", "-", "-"))', 't_mk, k_mk, a_mk, pref_s = op_info["cars"].get(cn, ("-", "-", "-", ""))')
e = e.replace('new_rem = f"{base_rem},OP印:{t_mk}', 'new_rem = f"{base_rem},府県:{pref_s},OP印:{t_mk}')
with open("src/external_sites.py", "w", encoding="utf-8") as f:
    f.write(e)

import sqlite3
from external_sites import fetch_external_predictions_for_date
conn = sqlite3.connect("data/keirin_ai_lab.db")
dates = [r[0] for r in conn.execute("SELECT DISTINCT race_date FROM races ORDER BY race_date DESC LIMIT 3").fetchall()]
conn.close()
for d in dates:
    fetch_external_predictions_for_date(d)
print("所属府県＆地域連携データの反映完了！")
