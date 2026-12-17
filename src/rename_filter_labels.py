with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

code = code.replace(
    '["すべて表示（確定＋未確定）", "⏳ 未確定（これから発走のみ）", "✅ 確定済み（結果ありのみ）", "🔥 3社以上本命一致", "⭐ OP自信度★★★", "🎯 当AI本命確率40%以上"]',
    '["📋 本日の全レース（発走前＋発走済み）", "🚴 発走前（これから始まるレース）", "🏁 発走済み（結果確定レース）", "🔥 3社以上本命一致", "⭐ OP自信度★★★", "🎯 当AI本命確率40%以上"]'
).replace(
    'if flt == "⏳ 未確定（これから発走のみ）" and is_comp: continue',
    'if flt == "🚴 発走前（これから始まるレース）" and is_comp: continue'
).replace(
    'if flt == "✅ 確定済み（結果ありのみ）" and not is_comp: continue',
    'if flt == "🏁 発走済み（結果確定レース）" and not is_comp: continue'
)

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("絞り込みプルダウンの「発走前 / 発走済み」表記への変更完了！")
