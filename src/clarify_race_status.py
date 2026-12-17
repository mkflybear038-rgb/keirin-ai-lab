with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. カード右上の状態バッジを「🏁 終了済み (結果: 4-2-1)」vs「🚴 発走前 (未確定)」に明確化
code = code.replace(
    's_txt = f"確定 {r_info[\'res_123\']}" if r_info["is_comp"] else "発走前・予想"',
    's_txt = f"🏁 終了済み（結果: {r_info[\'res_123\']}）" if r_info["is_comp"] else "🚴 発走前（未確定）"'
)

# 2. 終了済みレースでは「(オッズ未確定)」の紛らわしい表示を消し、実オッズがある場合のみ表示
old_card_bet = '''      <div style="display:flex;justify-content:space-between;font-size:13px;padding-top:4px;border-top:1px dashed #EEE;">
        <div><b>2車複:</b> {combo_html(r_info['c2_s'])} <small>({r_info['o2_txt']})</small></div>
        <div><b>3連複:</b> {combo_html(r_info['c3_s'])} <small>({r_info['o3_txt']})</small></div>
      </div>'''

new_card_bet = '''      <div style="display:flex;justify-content:space-between;font-size:13px;padding-top:4px;border-top:1px dashed #EEE;">
        <div><b>2車複予想:</b> {combo_html(r_info['c2_s'])} <small>{"" if (r_info["is_comp"] and "未確定" in r_info["o2_txt"]) else f"({r_info[\'o2_txt\']})"}</small></div>
        <div><b>3連複予想:</b> {combo_html(r_info['c3_s'])} <small>{"" if (r_info["is_comp"] and "未確定" in r_info["o3_txt"]) else f"({r_info[\'o3_txt\']})"}</small></div>
      </div>'''

code = code.replace(old_card_bet, new_card_bet)

# 3. 1レース詳細(t1)のレース番号プルダウンにも「【🏁終了済み】/【🚴発走前】」を直接表示
old_sr = 'sr = c3.selectbox("レース番号", sorted(df[(df["race_date"] == sd) & (df["velodrome_name"] == sv)]["race_number"].unique()), format_func=lambda x: f"{x}R", key="s_rnum")'
new_sr = '''sub_sv = df[(df["race_date"] == sd) & (df["velodrome_name"] == sv)]
        r_status_map = {}
        for rn_k, g_k in sub_sv.groupby("race_number"):
            a1_k = g_k[g_k["finish_rank"]==1]
            if not a1_k.empty:
                gs_k = g_k.sort_values("finish_rank")
                r_str_k = "-".join(str(int(x)) for x in gs_k["car_number"].iloc[:3])
                r_status_map[rn_k] = f"{rn_k}R 【🏁終了済み・結果:{r_str_k}】"
            else:
                r_status_map[rn_k] = f"{rn_k}R 【🚴発走前・未確定】"
        sr = c3.selectbox("レース番号（状態）", sorted(r_status_map.keys()), format_func=lambda x: r_status_map[x], key="s_rnum")'''

code = code.replace(old_sr, new_sr)

# 4. レース内訳メトリクスも「終了済み / 発走前」に統一
code = code.replace('k1.metric("📊 レース内訳", f"確定{tc}R / 未確定{len(df_r)-tc}R")', 'k1.metric("📊 本日進行状況", f"🏁終了{tc}R / 🚴発走前{len(df_r)-tc}R")')

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("全タブ共通の「🏁 終了済み／🚴 発走前」明確化アップデート完了！")
