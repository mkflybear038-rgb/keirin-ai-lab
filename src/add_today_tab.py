with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

old_tabs = 't_multi, t1, t2 = st.tabs(["📋 全レース一覧", "🎯 1レース詳細", "💰 回収率＆精度"])'
new_tabs = '''t_today, t_multi, t1, t2 = st.tabs(["🔥 本日のレース", "📋 過去・日程別一覧", "🎯 1レース詳細", "💰 回収率＆精度"])

    def render_race_list_section(target_date, key_prefix):
        mc1, mc2 = st.columns(2)
        velos = sorted(df[df["race_date"] == target_date]["velodrome_name"].unique())
        msv = mc1.selectbox("競輪場", ["全競輪場まとめて表示"] + velos, key=f"{key_prefix}_velo")
        flt = mc2.selectbox("🔍 絞り込み", ["すべて表示（確定＋未確定）", "⏳ 未確定（これから発走のみ）", "✅ 確定済み（結果ありのみ）", "🔥 3社以上本命一致", "⭐ OP自信度★★★", "🎯 当AI本命確率40%以上"], key=f"{key_prefix}_flt")

        sub_df = df[df["race_date"] == target_date].copy()
        if msv != "全競輪場まとめて表示": sub_df = sub_df[sub_df["velodrome_name"] == msv]

        rows, cards = [], []
        for (vn, rn, rid), grp in sub_df.groupby(["velodrome_name", "race_number", "race_id"]):
            g = grp.copy().sort_values("car_number")
            for k, col in [("印", "kd_mark"), ("OP印", "op_mark"), ("OP星", "op_star"), ("CH印", "ch_mark")]:
                g[col] = g["remark"].apply(lambda x: get_tag(x, k))
            pw = bundle["model_win"].predict_proba(g[bundle["feature_cols"]])[:, 1]
            g["pred_win_prob"] = pw / pw.sum()
            rk = g.sort_values("pred_win_prob", ascending=False).reset_index(drop=True)
            p1, p2, p3 = rk.iloc[0], rk.iloc[1], rk.iloc[2]
            c2_s = "=".join(map(str, sorted([int(p1["car_number"]), int(p2["car_number"])])))
            c3_s = "=".join(map(str, sorted([int(p1["car_number"]), int(p2["car_number"]), int(p3["car_number"])])))
            df_p, o3, o2 = load_payouts_and_odds(rid)
            o2_t = f"{o2[c2_s]:.1f}倍" if (c2_s in o2 and o2[c2_s]<9000) else f"目安{round(1.0/max(p1['pred_win_prob']*p2['pred_win_prob']*2.5,0.05),1)}倍"
            o3_t = f"{o3[c3_s]:.1f}倍" if (c3_s in o3 and o3[c3_s]<9000) else f"目安{round(1.0/max(p1['pred_win_prob']*p2['pred_win_prob']*p3['pred_win_prob']*8.0,0.02),1)}倍"

            kd_c = int(rk[rk["kd_mark"]=="◎"].iloc[0]["car_number"]) if not rk[rk["kd_mark"]=="◎"].empty else "-"
            op_c = int(rk[rk["op_mark"]=="◎"].iloc[0]["car_number"]) if not rk[rk["op_mark"]=="◎"].empty else "-"
            ch_c = int(rk[rk["ch_mark"]=="◎"].iloc[0]["car_number"]) if not rk[rk["ch_mark"]=="◎"].empty else "-"
            star = g["op_star"].iloc[0]
            ai_c = int(p1["car_number"])
            ai_prob = p1["pred_win_prob"] * 100
            agree = sum(1 for c in [kd_c, op_c, ch_c] if c == ai_c)
            judge = f"🔥{agree+1}社一致" if agree >= 2 else ("◎一部一致" if agree == 1 else "⚡評価割れ")

            gs = g.sort_values("finish_rank")
            a1, a2, a3 = gs[gs["finish_rank"]==1], gs[gs["finish_rank"]==2], gs[gs["finish_rank"]==3]
            is_comp = not a1.empty
            if flt == "⏳ 未確定（これから発走のみ）" and is_comp: continue
            if flt == "✅ 確定済み（結果ありのみ）" and not is_comp: continue
            if flt == "🔥 3社以上本命一致" and agree < 2: continue
            if flt == "⭐ OP自信度★★★" and "★★★" not in star: continue
            if flt == "🎯 当AI本命確率40%以上" and ai_prob < 40.0: continue

            res_123 = "未確定" if not is_comp else f"{int(a1.iloc[0]['car_number'])}-{int(a2.iloc[0]['car_number']) if not a2.empty else '-'}-{int(a3.iloc[0]['car_number']) if not a3.empty else '-'}"
            p2_r, p3_r = df_p[df_p["賭け式"] == "2車複"], df_p[df_p["賭け式"] == "3連複"]
            pay2 = f"{p2_r.iloc[0]['組み合わせ']} ({p2_r.iloc[0]['払戻金_円']:,}円)" if not p2_r.empty else "-"
            pay3 = f"{p3_r.iloc[0]['組み合わせ']} ({p3_r.iloc[0]['払戻金_円']:,}円)" if not p3_r.empty else "-"

            l_raw = g["line_formation_pred"].iloc[0] if "line_formation_pred" in g.columns else ""
            c_regs = get_car_regions(rid)
            l_h = format_line_with_region(l_raw, c_regs, as_html=True)
            l_t = format_line_with_region(l_raw, c_regs, as_html=False)

            cards.append({"velo": vn, "rnum": rn, "n_cars": len(g), "line_html": l_h, "grade": g["race_grade"].iloc[0], "is_comp": is_comp, "res_123": res_123, "ai_c": ai_c, "ai_name": p1["rider_name"], "ai_prob": ai_prob, "judge": judge, "star": star if star!="-" else "", "kd_c": kd_c, "op_c": op_c, "ch_c": ch_c, "c2_s": c2_s, "c3_s": c3_s, "o2_txt": o2_t, "o3_txt": o3_t, "pay2": pay2, "pay3": pay3})
            rows.append({"競輪場": vn, "R": f"{rn}R", "車立て": f"{len(g)}車", "確定並び(地域連携)": l_t, "OP星": star, "当AI本命": f"{CAR_BADGE.get(ai_c,'')} {p1['rider_name']} ({ai_prob:.0f}%)", "Kドリ": CAR_BADGE.get(kd_c, "-") if kd_c!="-" else "-", "OP_AI": CAR_BADGE.get(op_c, "-") if op_c!="-" else "-", "チャリ": CAR_BADGE.get(ch_c, "-") if ch_c!="-" else "-", "判定": judge, "2車複": f"{c2_s} ({o2_t})", "3連複": f"{c3_s} ({o3_t})", "着順": res_123, "2車複払戻": pay2, "3連複払戻": pay3, "_ai": str(ai_c)})

        df_r = pd.DataFrame(rows)
        if not df_r.empty:
            cr = df_r[df_r["着順"] != "未確定"]
            tc = len(cr)
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("📊 レース内訳", f"確定{tc}R / 未確定{len(df_r)-tc}R")
            if tc > 0:
                h1 = sum(1 for _, r in cr.iterrows() if str(r["着順"]).split("-")[0] == r["_ai"])
                h2 = sum(1 for _, r in cr.iterrows() if r["2車複"].split(" ")[0] == r["2車複払戻"].split(" ")[0] and r["2車複払戻"] != "-")
                h3 = sum(1 for _, r in cr.iterrows() if r["3連複"].split(" ")[0] == r["3連複払戻"].split(" ")[0] and r["3連複払戻"] != "-")
                k2.metric("🥇 1着的中", f"{h1/tc*100:.1f}%", f"{h1}/{tc}R")
                k3.metric("🥈 2車複的中", f"{h2/tc*100:.1f}%", f"{h2}/{tc}R")
                k4.metric("🏆 3連複的中", f"{h3/tc*100:.1f}%", f"{h3}/{tc}R")
            if "スマホ" in view_mode:
                for ci in cards: render_mobile_race_card(ci)
            else:
                st.dataframe(df_r.drop(columns=["_ai"]), use_container_width=True, hide_index=True, height=900)
        else:
            st.info("該当レースがありません（左上の管理メニューから「本日・明日の予定＆4社予想を更新」を押してください）。")

    with t_today:
        today_s = datetime.now(JST).strftime("%Y-%m-%d")
        st.subheader(f"🔥 本日（{today_s}）の開催レース一覧")
        render_race_list_section(today_s, "td")'''

code = code.replace(old_tabs, new_tabs)

# 既存の with t_multi: ブロックを関数呼び出しに置き換えてスッキリ整理
start_m = code.index("    with t_multi:")
end_m = code.index("    with t1:")
new_multi_block = '''    with t_multi:
        all_dates = sorted(df["race_date"].unique(), reverse=True)
        msd = st.selectbox("開催日を選択", all_dates, key="m_date")
        render_race_list_section(msd, "ml")

'''
code = code[:start_m] + new_multi_block + code[end_m:]

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("「🔥 本日のレース」専用タブの追加完了！")
