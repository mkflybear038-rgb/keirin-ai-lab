# 1. features.py のライン解析を「地域自動分割対応（過去データ・本日データ完全統一）」に修正
with open("src/features.py", "r", encoding="utf-8") as f:
    f_code = f.read()

old_parse = '''def parse_line_info(line_str: str, car_numbers: list) -> dict:
    info = {cn: {"line_size": 1, "line_pos": 0, "line_id": cn} for cn in car_numbers}
    if not line_str or not isinstance(line_str, str):
        return info
    cleaned = line_str.replace("←", "").strip()
    # スラッシュ(/)またはハイフン区切り、2つ以上の空白でライングループを分割
    if "/" in cleaned:
        groups = [g.strip() for g in cleaned.split("/") if g.strip()]
    elif re.search(r"\\s{2,}", cleaned):
        groups = [g.strip() for g in re.split(r"\\s{2,}", cleaned) if g.strip()]
    else:
        # 1スペース区切りの場合は単一表記として各車番を抽出
        groups = [cleaned]

    for g_idx, grp in enumerate(groups):
        nums = [int(x) for x in re.findall(r"([1-9])", grp)]
        if not nums:
            continue
        size = len(nums)
        for idx, cn in enumerate(nums):
            if cn in info:
                info[cn] = {
                    "line_size": size,
                    "line_pos": 0 if size == 1 else (idx + 1),
                    "line_id": g_idx + 1
                }
    return info'''

new_parse = '''PREF_BLOCK_F = {
    "北海道":"北日本","青森":"北日本","岩手":"北日本","宮城":"北日本","秋田":"北日本","山形":"北日本","福島":"北日本",
    "茨城":"関東南関","栃木":"関東南関","群馬":"関東南関","埼玉":"関東南関","東京":"関東南関","新潟":"関東南関","山梨":"関東南関","長野":"関東南関","千葉":"関東南関","神奈川":"関東南関","静岡":"関東南関",
    "富山":"中部近畿","石川":"中部近畿","福井":"中部近畿","岐阜":"中部近畿","愛知":"中部近畿","三重":"中部近畿","滋賀":"中部近畿","京都":"中部近畿","大阪":"中部近畿","兵庫":"中部近畿","奈良":"中部近畿","和歌山":"中部近畿",
    "鳥取":"中四国","島根":"中四国","岡山":"中四国","広島":"中四国","山口":"中四国","徳島":"中四国","香川":"中四国","愛媛":"中四国","高知":"中四国",
    "福岡":"九州","佐賀":"九州","長崎":"九州","熊本":"九州","大分":"九州","宮崎":"九州","鹿児島":"九州","沖縄":"九州"
}

def parse_line_info(line_str: str, car_numbers: list, remarks: list = None) -> dict:
    info = {cn: {"line_size": 1, "line_pos": 0, "line_id": cn} for cn in car_numbers}
    if not line_str or not isinstance(line_str, str):
        return info
    cleaned = line_str.replace("←", "").strip()
    groups = []
    if "/" in cleaned:
        for g in cleaned.split("/"):
            nums = [int(x) for x in re.findall(r"([1-9])", g)]
            if nums: groups.append(nums)
    else:
        nums = [int(x) for x in re.findall(r"([1-9])", cleaned)]
        if nums:
            blk_map = {}
            if remarks:
                for cn, rem in zip(car_numbers, remarks):
                    for p, b in PREF_BLOCK_F.items():
                        if p in str(rem): blk_map[cn] = b; break
            cur = [nums[0]]
            for n in nums[1:]:
                bp, bc = blk_map.get(cur[-1], ""), blk_map.get(n, "")
                if bp and bp == bc and len(cur) < 4:
                    cur.append(n)
                else:
                    groups.append(cur); cur = [n]
            if cur: groups.append(cur)

    for g_idx, nums in enumerate(groups):
        size = len(nums)
        for idx, cn in enumerate(nums):
            if cn in info:
                info[cn] = {"line_size": size, "line_pos": 0 if size == 1 else (idx + 1), "line_id": g_idx + 1}
    return info'''

f_code = f_code.replace(old_parse, new_parse).replace("parsed = parse_line_info(l_str, c_list)", "parsed = parse_line_info(l_str, c_list, grp['remark'].tolist())")
with open("src/features.py", "w", encoding="utf-8") as f:
    f.write(f_code)

# 2. collector.py の collect_upcoming_races も全国全場（ナイター・ミッドナイト含む）完全取得に統一
with open("src/collector.py", "r", encoding="utf-8") as f:
    c_code = f.read()

start_up = c_code.index("def collect_upcoming_races(")
new_up_func = '''def collect_upcoming_races(max_races=200):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    s = make_session()
    total_saved = 0
    for day_offset in:
        dt = datetime.now(JST) + timedelta(days=day_offset)
        d_compact = dt.strftime("%Y%m%d")
        base_u = f"{BASE_DOMAIN}/racecard/{dt.strftime('%Y/%m/%d')}/"
        try:
            r = s.get(base_u, timeout=15)
            r.encoding = r.apparent_encoding
            soup = BeautifulSoup(r.text, "lxml")
        except Exception:
            continue
        v_urls, r_urls = set(), set()
        for a in soup.find_all("a", href=True):
            fu = (a["href"] if a["href"].startswith("http") else BASE_DOMAIN + a["href"]).split("?")[0].rstrip("/") + "/"
            if "/racedetail/" in fu and d_compact in fu: r_urls.add(fu)
            elif "/racecard/" in fu and d_compact in fu and fu != base_u: v_urls.add(fu)
        for vu in sorted(v_urls):
            try:
                time.sleep(0.2)
                rv = s.get(vu, timeout=15)
                rv.encoding = rv.apparent_encoding
                sv = BeautifulSoup(rv.text, "lxml")
                for a in sv.find_all("a", href=True):
                    if "/racedetail/" in a["href"] and d_compact in a["href"]:
                        r_urls.add((a["href"] if a["href"].startswith("http") else BASE_DOMAIN + a["href"]).split("?")[0].rstrip("/") + "/")
            except Exception:
                pass
        todo = []
        for u in sorted(r_urls)[:max_races]:
            ex = cur.execute("SELECT race_id FROM races WHERE source_url=?", (u,)).fetchone()
            if ex and cur.execute("SELECT 1 FROM entries WHERE race_id=? AND finish_rank IS NOT NULL LIMIT 1", (ex[0],)).fetchone():
                continue
            todo.append((u, True))
        if todo:
            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(fetch_and_parse_worker, todo))
            total_saved += save_parsed_batch(results, conn)
    conn.close()
    return total_saved
'''
c_code = c_code[:start_up] + new_up_func
with open("src/collector.py", "w", encoding="utf-8") as f:
    f.write(c_code)

print("特徴量統一＆更新ボタンの全国全場対応完了！AIモデルの再学習を開始します...")
