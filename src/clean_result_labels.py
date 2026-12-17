with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. 「AI予想オッズ ○.○倍」の表記を廃止し、実オッズがない場合は「オッズ未確定」に統一
code = code.replace(
    'return f"{comb} 【実オッズ {od[comb]:.1f}倍】" if (comb in od and od[comb] < 9000) else f"{comb} 【AI予想オッズ {fb:.1f}倍】"',
    'return f"{comb} ({od[comb]:.1f}倍)" if (comb in od and od[comb] < 9000) else f"{comb} (オッズ未確定)"'
).replace(
    'f"実オッズ {o2[c2_s]:.1f}倍" if (c2_s in o2 and o2[c2_s]<9000) else f"AI予想オッズ {round(1.0/max(p1[\'pred_win_prob\']*p2[\'pred_win_prob\']*2.5,0.05),1)}倍"',
    'f"{o2[c2_s]:.1f}倍" if (c2_s in o2 and o2[c2_s]<9000) else "オッズ未確定"'
).replace(
    'f"実オッズ {o3[c3_s]:.1f}倍" if (c3_s in o3 and o3[c3_s]<9000) else f"AI予想オッズ {round(1.0/max(p1[\'pred_win_prob\']*p2[\'pred_win_prob\']*p3[\'pred_win_prob\']*8.0,0.02),1)}倍"',
    'f"{o3[c3_s]:.1f}倍" if (c3_s in o3 and o3[c3_s]<9000) else "オッズ未確定"'
).replace(
    'f"オッズ未発売・AI想定{round(n_sims/max(v,1),1)}倍"',
    '"オッズ未確定"'
)

# 2. 1レース詳細(t1)のバナー文言を「実際の結果：確定済み / 未確定」に明確化
code = code.replace(
    'st.success(f"🏁 **【結果確定済み】**',
    'st.success(f"🏁 **【実際の結果：確定済み】**'
).replace(
    'st.warning("🚴 **【発走前・予想モード】** このレースはまだ結果が確定していません。")',
    'st.warning("⏳ **【実際の結果：未確定】** 🥇1着: 未確定 ｜ 🥈2着: 未確定 ｜ 🥉3着: 未確定 　💰 確定払戻: 未確定")'
)

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("「実際の結果（確定/未確定）」＆「オッズ未確定」表記の更新完了！")
