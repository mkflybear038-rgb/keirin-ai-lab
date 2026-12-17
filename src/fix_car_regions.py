with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

start_idx = code.index("def get_car_regions(race_id: int)")
end_idx = code.index("def split_smart_lines(")

new_get_car = '''def get_car_regions(race_id: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT car_number, remark FROM entries WHERE race_id=?", (int(race_id),)).fetchall()
    conn.close()
    res = {}
    for cn, rem in rows:
        pref, reg = "", ""
        m_p = re.search(r"府県:([^,]*)", str(rem))
        if m_p and m_p.group(1):
            pref = m_p.group(1).strip()
            reg = PREF_REGION.get(pref, "")
        if not pref:
            for p, r in PREF_REGION.items():
                if p in str(rem):
                    pref, reg = p, r; break
        res[int(cn)] = (pref[:2] if pref and pref != "北海道" else ("北海" if pref == "北海道" else ""), reg)
    return res

'''

code = code[:start_idx] + new_get_car + code[end_idx:]
with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("get_car_regions 修正完了！")
