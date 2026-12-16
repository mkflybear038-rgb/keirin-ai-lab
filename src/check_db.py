import sqlite3
import pandas as pd

conn = sqlite3.connect("data/keirin_ai_lab.db")
print("=== 1. レース一覧 (races) ===")
print(pd.read_sql_query("SELECT race_id, race_date, velodrome_name, race_number, race_grade, distance, line_formation_pred FROM races;", conn))

print("\n=== 2. 選手データサンプル (entries: 最初の1レース分) ===")
print(pd.read_sql_query("SELECT car_number, rider_name, rider_class, age, competition_score, win_rate, finish_rank, winning_trick, remark FROM entries WHERE race_id = 1;", conn))

print("\n=== 3. 払戻金件数 (payouts) ===")
print(pd.read_sql_query("SELECT COUNT(*) as payout_count FROM payouts;", conn))
conn.close()
