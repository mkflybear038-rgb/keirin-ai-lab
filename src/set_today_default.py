with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

old_m = 'msd = mc1.selectbox("開催日", sorted(df["race_date"].unique(), reverse=True), key="m_date")'
new_m = '''all_dates = sorted(df["race_date"].unique(), reverse=True)
        today_str = datetime.now(JST).strftime("%Y-%m-%d")
        def_idx = all_dates.index(today_str) if today_str in all_dates else 0
        msd = mc1.selectbox("開催日", all_dates, index=def_idx, key="m_date")'''

old_s = 'sd = c1.selectbox("開催日", sorted(df["race_date"].unique(), reverse=True), key="s_date")'
new_s = 'sd = c1.selectbox("開催日", all_dates, index=def_idx, key="s_date")'

old_k1 = 'k1.metric("📊 確定R", f"{tc}/{len(df_r)}R")'
new_k1 = 'k1.metric("📊 本日内訳", f"確定{tc}R / 未確定{len(df_r)-tc}R")'

code = code.replace(old_m, new_m).replace(old_s, new_s).replace(old_k1, new_k1)
with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("今日の確定＋未確定の自動同時表示の設定完了！")
