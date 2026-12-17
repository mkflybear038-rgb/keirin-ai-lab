with open("src/collector.py", "r", encoding="utf-8") as f:
    c_code = f.read()

old_line = '''    lpred = None
    for el in soup.find_all(["div", "p", "dl", "tr"]):
        t_el = el.get_text(" ", strip=True)
        if "並び予想" in t_el and "←" in t_el and len(t_el) < 120:
            raw_html = re.sub(r"(<span[^>]*space[^>]*>|&nbsp;\\s*&nbsp;|<br\\s*/?>)", " / ", str(el), flags=re.I)
            clean_txt = BeautifulSoup(raw_html, "lxml").get_text(" ", strip=True)
            m_l = re.search(r"←\\s*([1-9\\s/\\-]+)", clean_txt)
            if m_l:
                lpred = "← " + re.sub(r"\\s+", " ", m_l.group(1)).strip()
                break'''

new_line = '''    lpred = None
    for el in soup.find_all(["div", "dl", "p", "table"]):
        t_el = el.get_text(" ", strip=True)
        if ("並び予想" in t_el or "周回予想" in t_el) and "←" in t_el and len(t_el) < 150:
            raw_h = re.sub(r"(<span[^>]*class=[\"'][^\"']*(?:space|line|sep)[^\"']*[\"'][^>]*>|&nbsp;\\s*&nbsp;|　)", " / ", str(el), flags=re.I)
            clean_t = BeautifulSoup(raw_h, "lxml").get_text(" ", strip=True)
            m_l = re.search(r"←\\s*([1-9\\s/\\-]+)", clean_t)
            if m_l:
                parts = [re.sub(r"\\s+", "-", p.strip()) for p in m_l.group(1).split("/") if re.sub(r"\\s+", "", p)]
                lpred = "← " + " / ".join(parts)
                break'''

c_code = c_code.replace(old_line, new_line)
with open("src/collector.py", "w", encoding="utf-8") as f:
    f.write(c_code)

with open("src/features.py", "r", encoding="utf-8") as f:
    f_code = f.read()

add_feat = '''    df["is_9cars"] = (df["field_size"] >= 9).astype(int)
    df["line_share"] = df["line_size"] / df["field_size"].replace(0, 1)
    max_line_score = df.groupby("race_id")["line_mean_score"].transform("max")
    df["is_strongest_line"] = (df["line_mean_score"] >= max_line_score - 0.01).astype(int)
    df["target_win"] = (df["finish_rank"] == 1).astype(int)'''

if "is_9cars" not in f_code:
    f_code = f_code.replace('    df["target_win"] = (df["finish_rank"] == 1).astype(int)', add_feat)
    with open("src/features.py", "w", encoding="utf-8") as f:
        f.write(f_code)

with open("src/train_models.py", "r", encoding="utf-8") as f:
    t_code = f.read()

if "is_9cars" not in t_code:
    t_code = t_code.replace('"line_score_diff"', '"line_score_diff", "is_9cars", "line_share", "is_strongest_line"')
    with open("src/train_models.py", "w", encoding="utf-8") as f:
        f.write(t_code)

print("確定並び＆車立て特徴量の組み込み完了！再学習を開始します...")
