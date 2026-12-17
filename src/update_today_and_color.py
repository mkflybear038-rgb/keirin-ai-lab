with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. スマホカードと詳細枠の文字色をくっきり濃い黒(#111827)に統一（ダークモード干渉を完全防止）
code = code.replace(
    'background:#FFFFFF;box-shadow:0 2px 5px rgba(0,0,0,0.05);">',
    'background:#FFFFFF;color:#111827;box-shadow:0 2px 6px rgba(0,0,0,0.08);">'
).replace(
    'color:#666;',
    'color:#374151;font-weight:600;'
).replace(
    'color:#444;background:#F5F7FA;',
    'color:#111827;background:#F3F4F6;border:1px solid #E5E7EB;'
).replace(
    'color:#1A237E;background:#E8EAF6;',
    'color:#111827;background:#E8EAF6;border:1px solid #C5CAE9;'
).replace(
    'color:#37474F;font-weight:bold;',
    'color:#1F2937;font-weight:bold;'
).replace(
    'background:#F0F4F8;padding:10px 14px;border-radius:10px;margin-bottom:10px;border-left:5px solid #1E88E5;',
    'background:#F0F4F8;color:#111827;padding:10px 14px;border-radius:10px;margin-bottom:10px;border-left:5px solid #1E88E5;'
)

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)

# 2. 本日(2026-12-17)のすでに終了しているレースの結果・払戻金を取得して反映
import collector
collector.collect_past_days(0)
print("文字色の高コントラスト化＆本日の確定結果の反映完了！")
