with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. オッズ表記を「確定/発売中 ○.○倍」vs「AI予想オッズ ○.○倍」に明確化
code = code.replace(
    'return f"{comb} ({od[comb]:.1f}倍)" if (comb in od and od[comb] < 9000) else f"{comb} (オッズ未発売・AI想定{fb:.1f}倍)"',
    'return f"{comb} 【実オッズ {od[comb]:.1f}倍】" if (comb in od and od[comb] < 9000) else f"{comb} 【AI予想オッズ {fb:.1f}倍】"'
).replace(
    'f"{o2[c2_s]:.1f}倍" if (c2_s in o2 and o2[c2_s]<9000) else f"オッズ未発売・AI想定{round(1.0/max(p1[\'pred_win_prob\']*p2[\'pred_win_prob\']*2.5,0.05),1)}倍"',
    'f"実オッズ {o2[c2_s]:.1f}倍" if (c2_s in o2 and o2[c2_s]<9000) else f"AI予想オッズ {round(1.0/max(p1[\'pred_win_prob\']*p2[\'pred_win_prob\']*2.5,0.05),1)}倍"'
).replace(
    'f"{o3[c3_s]:.1f}倍" if (c3_s in o3 and o3[c3_s]<9000) else f"オッズ未発売・AI想定{round(1.0/max(p1[\'pred_win_prob\']*p2[\'pred_win_prob\']*p3[\'pred_win_prob\']*8.0,0.02),1)}倍"',
    'f"実オッズ {o3[c3_s]:.1f}倍" if (c3_s in o3 and o3[c3_s]<9000) else f"AI予想オッズ {round(1.0/max(p1[\'pred_win_prob\']*p2[\'pred_win_prob\']*p3[\'pred_win_prob\']*8.0,0.02),1)}倍"'
)

# 2. 1レース詳細タブ(t1)の最上部に「結果確定パネル（着順＋払戻金）」または「発走前バッジ」を明確に表示
old_t1_head = '''        n_cars = len(rdf)'''
new_t1_head = '''        rs_t1 = rdf.sort_values("finish_rank")
        r1_t1, r2_t1, r3_t1 = rs_t1[rs_t1["finish_rank"]==1], rs_t1[rs_t1["finish_rank"]==2], rs_t1[rs_t1["finish_rank"]==3]
        if not r1_t1.empty:
            c1_s = f"{CAR_BADGE.get(int(r1_t1.iloc[0]['car_number']),'')} {r1_t1.iloc[0]['rider_name']}({r1_t1.iloc[0]['winning_trick'] or '-'})"
            c2_s = f"{CAR_BADGE.get(int(r2_t1.iloc[0]['car_number']),'')} {r2_t1.iloc[0]['rider_name']}" if not r2_t1.empty else "-"
            c3_s = f"{CAR_BADGE.get(int(r3_t1.iloc[0]['car_number']),'')} {r3_t1.iloc[0]['rider_name']}" if not r3_t1.empty else "-"
            p2_t1, p3_t1 = df_pay[df_pay["賭け式"]=="2車複"], df_pay[df_pay["賭け式"]=="3連複"]
            pay_s = f"2車複: {p2_t1.iloc[0]['組み合わせ']}({p2_t1.iloc[0]['払戻金_円']:,}円)" if not p2_t1.empty else "払戻未取得"
            pay_s += f" ／ 3連複: {p3_t1.iloc[0]['組み合わせ']}({p3_t1.iloc[0]['払戻金_円']:,}円)" if not p3_t1.empty else ""
            st.success(f"🏁 **【結果確定済み】** 🥇1着: **{c1_s}** ｜ 🥈2着: **{c2_s}** ｜ 🥉3着: **{c3_s}** 　💰 **{pay_s}**")
        else:
            st.warning("🚴 **【発走前・予想モード】** このレースはまだ結果が確定していません。")
        n_cars = len(rdf)'''

code = code.replace(old_t1_head, new_t1_head)

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("オッズ表記の明確化＆1レース詳細の確定結果パネル追加完了！")
