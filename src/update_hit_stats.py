with open("src/collector.py", "r", encoding="utf-8") as f:
    c_code = f.read()

c_code = c_code.replace("for d in range(0, 6):", "for d in range(0, 366):")
with open("src/collector.py", "w", encoding="utf-8") as f:
    f.write(c_code)

with open("src/app.py", "r", encoding="utf-8") as f:
    a_code = f.read()

a_code = a_code.replace('add_n = st.number_input("確定レース追加取得数", 10, 300, 50, 10)', 'add_n = st.number_input("確定レース追加取得数（最大1年分）", 10, 2000, 100, 50)')

old_sub = 'st.subheader(f"📋 {msd} {msv} — 4社予想比較＆買い目一覧（全{len(rows)}レース）")'
new_sub = '''df_rows = pd.DataFrame(rows)
        comp_rows = df_rows[df_rows["確定着順"] != "未確定"]
        if not comp_rows.empty:
            tot_c = len(comp_rows)
            hit_1st = sum(1 for _, r in comp_rows.iterrows() if str(r["確定着順"]).split("-")[0] in str(r["当AI本命"]).split(" ")[0])
            hit_2f = sum(1 for _, r in comp_rows.iterrows() if r["2車複 予想"].split(" ")[0] == r["2車複 払戻"].split(" ")[0] and r["2車複 払戻"] != "-")
            hit_3f = sum(1 for _, r in comp_rows.iterrows() if r["3連複 予想"].split(" ")[0] == r["3連複 払戻"].split(" ")[0] and r["3連複 払戻"] != "-")
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("📊 確定済みレース数", f"{tot_c} / {len(df_rows)} R", "リアルタイム集計")
            k2.metric("🥇 AI本命 1着的中率", f"{hit_1st/tot_c*100:.1f}%", f"{hit_1st}本 / {tot_c}R")
            k3.metric("🥈 2車複 本線的中率", f"{hit_2f/tot_c*100:.1f}%", f"{hit_2f}本 / {tot_c}R")
            k4.metric("🏆 3連複 本線的中率", f"{hit_3f/tot_c*100:.1f}%", f"{hit_3f}本 / {tot_c}R")
        st.subheader(f"📋 {msd} {msv} — 4社予想比較＆買い目一覧（全{len(rows)}レース）")'''

a_code = a_code.replace(old_sub, new_sub)
with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(a_code)
print("リアルタイム的中率パネル＆1年分収集対応の更新完了！")
