with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

old_block = '''            act_1 = g[g["finish_rank"] == 1]
            res_str = "未確定" if act_1.empty else f"{int(act_1.iloc[0]['car_number'])}番({act_1.iloc[0]['winning_trick'] or '-'})"
            p3_row = df_p[df_p["賭け式"] == "3連複"]
            pay_str = f"{p3_row.iloc[0]['組み合わせ']} ({p3_row.iloc[0]['払戻金_円']:,}円)" if not p3_row.empty else "-"
            rows.append({
                "競輪場": vn, "R": f"{rn}R", "AI本命": f"{int(p1['car_number'])}番 {p1['rider_name']} ({p1['pred_win_prob']*100:.0f}%)",
                "2車複 本線": c2_disp, "3連複 本線": c3_disp, "他サイト予想": ext_str, "AIとの違い・理由": diff_str, "1着結果": res_str, "3連複払戻": pay_str
            })'''

new_block = '''            gs = g.sort_values("finish_rank")
            a1, a2, a3 = gs[gs["finish_rank"]==1], gs[gs["finish_rank"]==2], gs[gs["finish_rank"]==3]
            if a1.empty:
                res_123, hit_tag = "未確定", "-"
            else:
                c1v = int(a1.iloc[0]["car_number"])
                c2v = int(a2.iloc[0]["car_number"]) if not a2.empty else 0
                c3v = int(a3.iloc[0]["car_number"]) if not a3.empty else 0
                res_123 = f"{c1v}-{c2v}-{c3v} ({a1.iloc[0]['winning_trick'] or '-'})"
                top3_set = {int(p1["car_number"]), int(p2["car_number"]), int(p3["car_number"])}
                if {c1v, c2v, c3v} == top3_set: hit_tag = "3連複的中🎉"
                elif {c1v, c2v} == {int(p1["car_number"]), int(p2["car_number"])}: hit_tag = "2車複的中🎯"
                elif c1v == int(p1["car_number"]): hit_tag = "1着的中◎"
                else: hit_tag = "外れ"
            p2_row = df_p[df_p["賭け式"] == "2車複"]
            p3_row = df_p[df_p["賭け式"] == "3連複"]
            pay2_str = f"{p2_row.iloc[0]['組み合わせ']} ({p2_row.iloc[0]['払戻金_円']:,}円)" if not p2_row.empty else "-"
            pay3_str = f"{p3_row.iloc[0]['組み合わせ']} ({p3_row.iloc[0]['払戻金_円']:,}円)" if not p3_row.empty else "-"
            rows.append({
                "競輪場": vn, "R": f"{rn}R", "AI本命": f"{int(p1['car_number'])}番 {p1['rider_name']} ({p1['pred_win_prob']*100:.0f}%)",
                "2車複 予想": c2_disp, "3連複 予想": c3_disp, "他サイト予想": ext_str, "AIとの違い・理由": diff_str,
                "確定着順(1-2-3着)": res_123, "2車複 払戻": pay2_str, "3連複 払戻": pay3_str, "AI判定": hit_tag
            })'''

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code.replace(old_block, new_block))
print("UI更新完了！")
