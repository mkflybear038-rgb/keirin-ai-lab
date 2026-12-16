with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

target = 'st.info(build_insights(rdf))'
replacement = '''st.info(build_insights(rdf))
        df_pay, o3, o2 = load_payouts_and_odds(rdf["race_id"].iloc[0])
        if not is_upcoming:
            st.markdown("#### 🏁 確定レース結果・払戻金＆AI的中判定")
            res_sorted = rdf.sort_values("finish_rank")
            r1 = res_sorted[res_sorted["finish_rank"] == 1]
            r2 = res_sorted[res_sorted["finish_rank"] == 2]
            r3 = res_sorted[res_sorted["finish_rank"] == 3]
            c1_str = f"{int(r1.iloc[0]['car_number'])}番 {r1.iloc[0]['rider_name']} ({r1.iloc[0]['winning_trick'] or '-'})" if not r1.empty else "-"
            c2_str = f"{int(r2.iloc[0]['car_number'])}番 {r2.iloc[0]['rider_name']} ({r2.iloc[0]['winning_trick'] or '-'})" if not r2.empty else "-"
            c3_str = f"{int(r3.iloc[0]['car_number'])}番 {r3.iloc[0]['rider_name']}" if not r3.empty else "-"
            ai_top_car = int(rdf.sort_values("pred_win_prob", ascending=False).iloc[0]["car_number"])
            hit_str = "🎉 AI1番人気 1着的中！" if (not r1.empty and int(r1.iloc[0]["car_number"]) == ai_top_car) else "AI1番人気は1着外"
            rc1, rc2, rc3, rc4 = st.columns(4)
            rc1.metric("🥇 1着（決まり手）", c1_str, hit_str)
            rc2.metric("🥈 2着（決まり手）", c2_str)
            rc3.metric("🥉 3着", c3_str)
            p3_row = df_pay[df_pay["賭け式"] == "3連複"]
            p2_row = df_pay[df_pay["賭け式"] == "2車複"]
            pay_label = f"3連複: {p3_row.iloc[0]['組み合わせ']} ({p3_row.iloc[0]['払戻金_円']:,}円)" if not p3_row.empty else "払戻データ未取得"
            pay_sub = f"2車複: {p2_row.iloc[0]['組み合わせ']} ({p2_row.iloc[0]['払戻金_円']:,}円)" if not p2_row.empty else "左の「確定レース結果・払戻金を取得」で反映"
            rc4.metric("💰 確定払戻金", pay_label, pay_sub)
            if not df_pay.empty:
                with st.expander("💰 全賭け式の確定払戻金一覧を見る", expanded=True):
                    st.dataframe(df_pay, use_container_width=True, hide_index=True)'''

code = code.replace(target, replacement).replace('df_pay, o3, o2 = load_payouts_and_odds(rdf["race_id"].iloc[0])\n        ', '')
with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
