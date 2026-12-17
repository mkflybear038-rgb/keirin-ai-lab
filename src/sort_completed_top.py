with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

old_render_loop = '''        df_r = pd.DataFrame(rows)
        if not df_r.empty:'''

new_render_loop = '''        # 🏁 終了済み（着順確定）を最上部に表示し、その中で競輪場・レース番号順に並べる
        cards.sort(key=lambda x: (0 if x["is_comp"] else 1, x["velo"], int(x["rnum"])))
        rows.sort(key=lambda x: (0 if x["着順"] != "未確定" else 1, x["競輪場"], int(str(x["R"]).replace("R", ""))))

        df_r = pd.DataFrame(rows)
        if not df_r.empty:'''

code = code.replace(old_render_loop, new_render_loop)
with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("「🏁 終了済み（着順確定）」の最上部表示アップデート完了！")
