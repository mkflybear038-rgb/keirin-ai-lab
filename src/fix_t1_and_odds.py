with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. 1レース詳細タブ(t1)の def_idx エラーを安全に修正
old_t1_date = 'sd = c1.selectbox("開催日", all_dates, index=def_idx, key="s_date")'
new_t1_date = '''t1_dates = sorted(df["race_date"].unique(), reverse=True)
        t1_today = datetime.now(JST).strftime("%Y-%m-%d")
        t1_idx = t1_dates.index(t1_today) if t1_today in t1_dates else 0
        sd = c1.selectbox("開催日", t1_dates, index=t1_idx, key="s_date")'''

code = code.replace(old_t1_date, new_t1_date)

# 2. オッズ未発売時の表記を「オッズ未発売（AI想定○.○倍）」に統一
code = code.replace('(目安{fb:.1f}倍)', '(オッズ未発売・AI想定{fb:.1f}倍)')
code = code.replace('f"目安{round(', 'f"オッズ未発売・AI想定{round(')

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("エラー修正＆オッズ未発売表記の反映完了！")
