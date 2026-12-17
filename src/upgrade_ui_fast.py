with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. ライン並びを色付き車番バッジHTMLに変換する関数を追加
line_helper = '''def line_html(line_str: str) -> str:
    if not line_str or not isinstance(line_str, str):
        return '<span style="color:#888;">並びデータなし</span>'
    cleaned = line_str.replace("←", "").strip()
    groups = [g.strip() for g in cleaned.split("/") if g.strip()] if "/" in cleaned else [cleaned]
    rendered = []
    for g in groups:
        nums = [int(x) for x in re.findall(r"([1-9])", g)]
        if nums:
            rendered.append("-".join(car_html(n) for n in nums))
    return "← " + " &nbsp;／&nbsp; ".join(rendered) if rendered else line_str
'''

if "def line_html" not in code:
    code = code.replace("def combo_html(comb_str: str) -> str:", line_helper + "\ndef combo_html(comb_str: str) -> str:")

# 2. 回収率バックテストの100倍高速化（一括ベクトル推論＋@st.cache_data）
old_roi = '''def run_roi_backtest(df_comp, bundle):'''
new_roi = '''@st.cache_data(ttl=3600)
def run_roi_backtest(_df_comp, _bundle):'''
code = code.replace(old_roi, new_roi).replace("def run_roi_backtest(_df_comp, _bundle):\n    conn = sqlite3.connect(DB_PATH)", "def run_roi_backtest(_df_comp, _bundle):\n    df_comp, bundle = _df_comp, _bundle\n    conn = sqlite3.connect(DB_PATH)")

old_loop = '''    for rid, grp in sub.groupby("race_id"):
        g = grp.copy().sort_values("car_number")
        pw = bundle["model_win"].predict_proba(g[bundle["feature_cols"]])[:, 1]
        g["pred_win_prob"] = pw / pw.sum()'''

new_loop = '''    sub = sub.sort_values(["race_id", "car_number"]).copy()
    sub["raw_pw"] = bundle["model_win"].predict_proba(sub[bundle["feature_cols"]])[:, 1]
    sub["pred_win_prob"] = sub["raw_pw"] / sub.groupby("race_id")["raw_pw"].transform("sum")
    for rid, g in sub.groupby("race_id", sort=False):'''

code = code.replace(old_loop, new_loop)

# 3. 1レース詳細画面に「車立て（7車/9車）」と「確定ライン並び図」を表示
old_t1 = '''        st.markdown("#### 🎯 AI厳選 3パターン予想（本命・展開・大穴）")'''
new_t1 = '''        n_cars = len(rdf)
        shada_txt = f"{n_cars}車立て（{'重賞・波乱傾向' if n_cars>=9 else '標準・ライン重視'}）"
        l_str = rdf["line_formation_pred"].iloc[0] if "line_formation_pred" in rdf.columns else ""
        st.markdown(f'<div style="background:#F0F4F8;padding:10px 14px;border-radius:10px;margin-bottom:10px;border-left:5px solid #1E88E5;"><b>🏟️ レース構成:</b> {shada_txt} &nbsp;｜&nbsp; <b>🔗 確定並び（ライン隊列）:</b> {line_html(l_str)}</div>', unsafe_allow_html=True)
        st.markdown("#### 🎯 AI厳選 3パターン予想（本命・展開・大穴）")'''

code = code.replace(old_t1, new_t1)

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("UI高速化＆車立て・色付きライン並び図の反映完了！")
