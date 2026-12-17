with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

smart_line_code = '''def split_smart_lines(line_str: str, rdf_sub: pd.DataFrame, car_regs: dict) -> list:
    # 並び順の車番リストを取得し、スラッシュ区切りがあればそれを使い、なければ地区の切り替わりで自動グループ化
    if not line_str or not isinstance(line_str, str):
        ordered = rdf_sub.sort_values("car_number")["car_number"].astype(int).tolist()
        return [[c] for c in ordered]
    cleaned = line_str.replace("←", "").strip()
    if "/" in cleaned:
        groups = []
        for g in cleaned.split("/"):
            nums = [int(x) for x in re.findall(r"([1-9])", g)]
            if nums: groups.append(nums)
        if groups: return groups

    nums = [int(x) for x in re.findall(r"([1-9])", cleaned)]
    if not nums:
        return [[int(c)] for c in rdf_sub["car_number"].tolist()]

    # 地区グループ（隣り合う地区も連携しやすいブロックとして判定）
    AREA_BLOCK = {"北日本":"北日本", "関東":"関東・南関", "南関":"関東・南関", "中部":"中部・近畿", "近畿":"中部・近畿", "中国":"中四国", "四国":"中四国", "九州":"九州"}
    groups, cur = [], [nums[0]]
    for n in nums[1:]:
        prev_reg = car_regs.get(cur[-1], ("", ""))[1]
        curr_reg = car_regs.get(n, ("", ""))[1]
        b_prev = AREA_BLOCK.get(prev_reg, prev_reg)
        b_curr = AREA_BLOCK.get(curr_reg, curr_reg)
        if b_prev and b_prev == b_curr and len(cur) < 4:
            cur.append(n)
        else:
            groups.append(cur)
            cur = [n]
    if cur: groups.append(cur)
    return groups

def build_rich_line_display(line_str: str, rdf_sub: pd.DataFrame, car_regs: dict, as_html: bool = True):
    groups = split_smart_lines(line_str, rdf_sub, car_regs)
    score_map = dict(zip(rdf_sub["car_number"].astype(int), rdf_sub["competition_score"].fillna(0)))
    role_map = {}
    rendered_groups = []

    for grp in groups:
        ace_cn = max(grp, key=lambda c: score_map.get(c, 0))
        regs = list(dict.fromkeys([car_regs.get(c, ("", ""))[1] for c in grp if car_regs.get(c, ("", ""))[1]]))
        reg_label = "・".join(regs[:2]) if regs else "単騎"

        if len(grp) == 1:
            c = grp[0]
            role_map[c] = "単騎（単独）"
            if as_html:
                rendered_groups.append(f'{car_html(c)}<small>({car_regs.get(c,("",""))[0]})</small> <span style="background:#E5E7EB;color:#111827;border-radius:4px;padding:1px 5px;font-size:11px;">単騎</span>')
            else:
                rendered_groups.append(f"{c}({car_regs.get(c,('',''))[0]})[単騎]")
        else:
            pos_names = ["先頭", "番手", "3番手", "4番手"]
            m_html, m_txt = [], []
            for idx, c in enumerate(grp):
                mates = "・".join(f"{m}番" for m in grp if m != c)
                p_str = pos_names[idx] if idx < len(pos_names) else f"{idx+1}番手"
                ace_tag = " 👑エース" if c == ace_cn else ""
                role_map[c] = f"{p_str}{ace_tag}（{mates}と連携）"
                if as_html:
                    crown = '<span style="color:#D97706;font-weight:bold;">👑エース</span>' if c == ace_cn else f'<small style="color:#4B5563;">({p_str})</small>'
                    m_html.append(f'{car_html(c)}<small>({car_regs.get(c,("",""))[0]})</small>{crown}')
                else:
                    m_txt.append(f"{c}{'(👑)' if c==ace_cn else ''}")
            if as_html:
                rendered_groups.append(f'<span style="background:#DBEAFE;color:#1E3A8A;border-radius:4px;padding:1px 5px;font-size:11px;font-weight:bold;margin-right:3px;">{reg_label}{len(grp)}車</span>' + " － ".join(m_html))
            else:
                rendered_groups.append(f"[{reg_label}{len(grp)}車]" + "-".join(m_txt))

    sep = " &nbsp;<b>／</b>&nbsp; " if as_html else " / "
    disp_str = ("← " + sep.join(rendered_groups)) if rendered_groups else "-"
    return disp_str, role_map
'''

code = code.replace("def format_line_with_region", smart_line_code + "\ndef format_line_with_region")

# 一覧＆スマホカードのライン生成を新関数に切り替え
code = code.replace(
    'l_h = format_line_with_region(l_raw, c_regs, as_html=True)\n            l_t = format_line_with_region(l_raw, c_regs, as_html=False)',
    'l_h, _ = build_rich_line_display(l_raw, g, c_regs, as_html=True)\n            l_t, _ = build_rich_line_display(l_raw, g, c_regs, as_html=False)'
)

# 1レース詳細の上部ライン表示と出走表の「ライン連携・役割」列を新関数に切り替え
old_t1_line = 'format_line_with_region(l_str, get_car_regions(rdf[\'race_id\'].iloc[0]), as_html=True)'
new_t1_line = 'build_rich_line_display(l_str, rdf, get_car_regions(rdf[\'race_id\'].iloc[0]), as_html=True)[0]'
code = code.replace(old_t1_line, new_t1_line)

old_role_col = '''        pos_labels = {0: "単騎", 1: "①先頭", 2: "②番手", 3: "③3番手", 4: "④4番手"}
        disp = pd.DataFrame({
            "人気": [f"{i+1}番" for i in range(len(m))], "車番": [CAR_BADGE.get(int(c), str(c)) for c in m["car_number"]], "選手名": m["rider_name"],
            "出身(地区)": [f"{c_regs_d.get(int(c),('',''))[0]}({c_regs_d.get(int(c),('',''))[1]})" if c_regs_d.get(int(c),('',''))[0] else "-" for c in m["car_number"]],
            "ライン役割": ["単騎" if int(sz)<=1 else f"{pos_labels.get(int(ps), str(ps)+'番手')}({int(sz)}車)" for sz, ps in zip(m.get("line_size", [1]*len(m)), m.get("line_pos", [0]*len(m)))],'''

new_role_col = '''        _, role_map_d = build_rich_line_display(l_str, rdf, c_regs_d, as_html=False)
        disp = pd.DataFrame({
            "人気": [f"{i+1}番" for i in range(len(m))], "車番": [CAR_BADGE.get(int(c), str(c)) for c in m["car_number"]], "選手名": m["rider_name"],
            "出身(地区)": [f"{c_regs_d.get(int(c),('',''))[0]}({c_regs_d.get(int(c),('',''))[1]})" if c_regs_d.get(int(c),('',''))[0] else "-" for c in m["car_number"]],
            "ライン連携・役割": [role_map_d.get(int(c), "-") for c in m["car_number"]],'''

code = code.replace(old_role_col, new_role_col)

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("「連携相手＆👑エース」表示のアップデート完了！")
