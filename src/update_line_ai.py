with open("src/collector.py", "r", encoding="utf-8") as f:
    c_code = f.read()

old_line_block = 'm_line = re.search(r"並び予想\\s*(←\\s*[^\\n]+?)(?:レース評|投票|予想担当)", soup.get_text(" ", strip=True))\n    lpred = m_line.group(1).strip() if m_line else None'
new_line_block = '''lpred = None
    for el in soup.find_all(["div", "p", "dl", "tr"]):
        t_el = el.get_text(" ", strip=True)
        if "並び予想" in t_el and "←" in t_el and len(t_el) < 120:
            raw_html = str(el)
            # 連続する空白タグやspan区切りをスラッシュに変換
            raw_html = re.sub(r"(<span[^>]*space[^>]*>|&nbsp;\s*&nbsp;|<br\s*/?>)", " / ", raw_html, flags=re.I)
            clean_txt = BeautifulSoup(raw_html, "lxml").get_text(" ", strip=True)
            m_l = re.search(r"←\s*([1-9\s/\-]+)", clean_txt)
            if m_l:
                lpred = "← " + re.sub(r"\s+", " ", m_l.group(1)).strip()
                break'''

c_code = c_code.replace(old_line_block, new_line_block)
with open("src/collector.py", "w", encoding="utf-8") as f:
    f.write(c_code)

with open("src/train_models.py", "r", encoding="utf-8") as f:
    t_code = f.read()

old_cols = '"bank_senko_fit", "bank_sashi_fit", "race_senko_count"'
new_cols = '"bank_senko_fit", "bank_sashi_fit", "race_senko_count", "line_size", "is_line_head", "is_line_second", "is_tanqi", "line_score_diff"'
t_code = t_code.replace(old_cols, new_cols)
with open("src/train_models.py", "w", encoding="utf-8") as f:
    f.write(t_code)
print("collector.py と train_models.py の更新完了！再学習を開始します...")
