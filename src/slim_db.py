import sqlite3, os
conn = sqlite3.connect("data/keirin_ai_lab.db")
cur = conn.cursor()
# 確定済み過去レースの不要なオッズ行（確定払戻金以外）を削除して劇的軽量化
cur.execute("DELETE FROM payouts WHERE bet_type LIKE '%オッズ' AND race_id IN (SELECT DISTINCT race_id FROM entries WHERE finish_rank IS NOT NULL)")
# 直近45日分より古いレース明細を整理（学習済みAIモデルには1年分の知識が保存済み）
cur.execute("DELETE FROM payouts WHERE race_id IN (SELECT race_id FROM races WHERE race_date < date('now', '-45 days'))")
cur.execute("DELETE FROM entries WHERE race_id IN (SELECT race_id FROM races WHERE race_date < date('now', '-45 days'))")
cur.execute("DELETE FROM races WHERE race_date < date('now', '-45 days')")
conn.commit()
cur.execute("VACUUM")
conn.close()
print(f"軽量化完了！クラウド用DBサイズ: {round(os.path.getsize('data/keirin_ai_lab.db')/1024/1024, 2)} MB")
