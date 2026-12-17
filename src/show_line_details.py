with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

old_func = '''def get_car_regions(race_id: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT car_number, remark FROM entries WHERE race_id=?", (int(race_id),)).fetchall()
    conn.close()
    res = {}
    for cn, rem in rows:
        reg = ""
        for p, r in PREF_REGION.items():
            if p in str(rem):
                reg = r; break
        res[int(cn)] = reg
    return res

def format_line_with_region(line_str: str, car_regs: dict = None, as_html: bool = True) -> str:
    if not line_str or not isinstance(line_str, str):
        return '<span style="color:#888;">並び未確定</span>' if as_html else "-"
    cleaned = line_str.replace("←", "").strip()
    groups = [g.strip() for g in cleaned.split("/") if g.strip()] if "/" in cleaned else [cleaned]
    out = []
    for g in groups:
        nums = [int(x) for x in re.findall(r"([1-9])", g)]
        if not nums: continue
        regs = list(dict.fromkeys([car_regs.get(n, "") for n in nums if car_regs and car_regs.get(n)]))
        r_tag = f"({'・'.join(regs[:2])})" if regs else ""
        if as_html:
            out.append("-".join(car_html(n) for n in nums) + f'<small style="color:#37474F;font-weight:bold;">{r_tag}</small>')
        else:
            out.append("-".join(str(n) for n in nums) + r_tag)
    sep = " &nbsp;／&nbsp; " if as_html else " / "
    return ("← " + sep.join(out)) if out else (line_str if not as_html else str(line_str))'''

new_func = '''def get_car_regions(race_id: int) -> dict:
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
        res[int(cn)] = (pref[:2] if pref != "北海道" else "北海", reg)
    return res

def format_line_with_region(line_str: str, car_regs: dict = None, as_html: bool = True) -> str:
    if not line_str or not isinstance(line_str, str):
        return '<span style="color:#888;">並び未確定</span>' if as_html else "-"
    cleaned = line_str.replace("←", "").strip()
    groups = [g.strip() for g in cleaned.split("/") if g.strip()] if "/" in cleaned else [cleaned]
    out = []
    for g in groups:
        nums = [int(x) for x in re.findall(r"([1-9])", g)]
        if not nums: continue
        regs = list(dict.fromkeys([car_regs[n][1] for n in nums if car_regs and n in car_regs and car_regs[n][1]]))
        cnt_txt = "単騎" if len(nums) == 1 else f"{''.join(regs[:2])}{len(nums)}車"
        if as_html:
            members = "-".join(f"{car_html(n)}<small>({car_regs[n][0]})</small>" if (car_regs and n in car_regs and car_regs[n][0]) else car_html(n) for n in nums)
            out.append(f'{members} <span style="background:#D1D5DB;color:#111827;border-radius:4px;padding:1px 4px;font-size:11px;font-weight:bold;">{cnt_txt}</span>')
        else:
            members = "-".join(f"{n}({car_regs[n][0]})" if (car_regs and n in car_regs and car_regs[n][0]) else str(n) for n in nums)
            out.append(f"{members}[{cnt_txt}]")
    sep = " &nbsp;／&nbsp; " if as_html else " / "
    return ("← " + sep.join(out)) if out else (line_str if not as_html else str(line_str))'''

code = code.replace(old_func, new_func)

old_disp = '''        m = rdf.merge(sim_df, left_on=["car_number", "rider_name"], right_on=["車番", "選手名"]).sort_values("pred_win_prob", ascending=False).reset_index(drop=True)
        disp = pd.DataFrame({
            "人気": [f"{i+1}番" for i in range(len(m))], "車番": [CAR_BADGE.get(int(c), str(c)) for c in m["car_number"]], "選手名": m["rider_name"],'''

new_disp = '''        c_regs_d = get_car_regions(rdf["race_id"].iloc[0])
        m = rdf.merge(sim_df, left_on=["car_number", "rider_name"], right_on=["車番", "選手名"]).sort_values("pred_win_prob", ascending=False).reset_index(drop=True)
        pos_labels = {0: "単騎", 1: "①先頭", 2: "②番手", 3: "③3番手", 4: "④4番手"}
        disp = pd.DataFrame({
            "人気": [f"{i+1}番" for i in range(len(m))], "車番": [CAR_BADGE.get(int(c), str(c)) for c in m["car_number"]], "選手名": m["rider_name"],
            "出身(地区)": [f"{c_regs_d.get(int(c),('',''))[0]}({c_regs_d.get(int(c),('',''))[1]})" if c_regs_d.get(int(c),('',''))[0] else "-" for c in m["car_number"]],
            "ライン役割": ["単騎" if int(sz)<=1 else f"{pos_labels.get(int(ps), str(ps)+'番手')}({int(sz)}車)" for sz, ps in zip(m.get("line_size", [1]*len(m)), m.get("line_pos", [0]*len(m)))],'''

code = code.replace(old_disp, new_disp)
with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("出身府県・地区・ライン役割の表示アップデート完了！")
