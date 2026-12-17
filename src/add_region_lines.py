with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

region_logic = '''PREF_REGION = {
    "北海道":"北日本","青森":"北日本","岩手":"北日本","宮城":"北日本","秋田":"北日本","山形":"北日本","福島":"北日本",
    "茨城":"関東","栃木":"関東","群馬":"関東","埼玉":"関東","東京":"関東","新潟":"関東","山梨":"関東","長野":"関東",
    "千葉":"南関","神奈川":"南関","静岡":"南関",
    "富山":"中部","石川":"中部","福井":"中部","岐阜":"中部","愛知":"中部","三重":"中部",
    "滋賀":"近畿","京都":"近畿","大阪":"近畿","兵庫":"近畿","奈良":"近畿","和歌山":"近畿",
    "鳥取":"中国","島根":"中国","岡山":"中国","広島":"中国","山口":"中国",
    "徳島":"四国","香川":"四国","愛媛":"四国","高知":"四国",
    "福岡":"九州","佐賀":"九州","長崎":"九州","熊本":"九州","大分":"九州","宮崎":"九州","鹿児島":"九州","沖縄":"九州"
}

def get_car_regions(race_id: int) -> dict:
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
    return ("← " + sep.join(out)) if out else (line_str if not as_html else str(line_str))
'''

if "PREF_REGION" not in code:
    code = code.replace("def line_html(line_str: str) -> str:", region_logic + "\ndef line_html(line_str: str) -> str:")

# スマホカード内にライン隊列＆地域を表示
old_card = '''      <div style="font-size:12px;color:#444;background:#F5F7FA;padding:6px 8px;border-radius:8px;margin-bottom:6px;">
        <b>4社◎比較:</b>'''
new_card = '''      <div style="font-size:12px;color:#1A237E;background:#E8EAF6;padding:5px 8px;border-radius:8px;margin-bottom:5px;">
        <b>🔗 並び({r_info['n_cars']}車):</b> {r_info['line_html']}
      </div>
      <div style="font-size:12px;color:#444;background:#F5F7FA;padding:6px 8px;border-radius:8px;margin-bottom:6px;">
        <b>4社◎比較:</b>'''
code = code.replace(old_card, new_card)

# ループ内でライン情報を生成してカードとPC表に渡す
old_append = '''            cards.append({"velo": vn, "rnum": rn,'''
new_append = '''            l_raw = g["line_formation_pred"].iloc[0] if "line_formation_pred" in g.columns else ""
            c_regs = get_car_regions(rid)
            l_h = format_line_with_region(l_raw, c_regs, as_html=True)
            l_t = format_line_with_region(l_raw, c_regs, as_html=False)
            cards.append({"velo": vn, "rnum": rn, "n_cars": len(g), "line_html": l_h,'''
code = code.replace(old_append, new_append)

old_row = '''            rows.append({"競輪場": vn, "R": f"{rn}R",'''
new_row = '''            rows.append({"競輪場": vn, "R": f"{rn}R", "車立て": f"{len(g)}車", "確定並び(地域連携)": l_t,'''
code = code.replace(old_row, new_row)

# 1レース詳細画面のライン表示も地域名つきに統一
code = code.replace("line_html(l_str)", "format_line_with_region(l_str, get_car_regions(rdf['race_id'].iloc[0]), as_html=True)")

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("全レース一覧＆スマホカードへのライン隊列・地域連携表示の追加完了！")
