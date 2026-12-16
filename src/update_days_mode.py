with open("src/collector.py", "r", encoding="utf-8") as f:
    c_code = f.read()

add_func = '''
def collect_past_days(days: int = 7):
    from external_sites import fetch_external_predictions_for_date
    conn = sqlite3.connect(DB_PATH)
    saved = 0
    for d in range(0, days + 1):
        dt = datetime.now(JST) - timedelta(days=d)
        date_str = dt.strftime("%Y-%m-%d")
        try:
            soup = fetch_soup(f"{BASE_DOMAIN}/raceresult/{dt.strftime('%Y/%m/%d')}/")
        except Exception:
            continue
        urls = list(dict.fromkeys([(h if h.startswith("http") else BASE_DOMAIN+h).split("?")[0].rstrip("/")+"/" for a in soup.find_all("a", href=True) for h in [a["href"]] if "/racedetail/" in h and re.search(r"/\\d{16}/?$", h.split("?")[0])]))
        for u in urls:
            if parse_and_save_race(u, conn, allow_unconfirmed=False):
                saved += 1
        fetch_external_predictions_for_date(date_str)
    conn.close()
    print(f"過去{days}日分の確定レース＆4社予想の取得完了！ 新規/更新レース数: {saved}件")
    return saved
'''

if "def collect_past_days" not in c_code:
    c_code = c_code + "\n" + add_func
    with open("src/collector.py", "w", encoding="utf-8") as f:
        f.write(c_code)

with open("src/app.py", "r", encoding="utf-8") as f:
    a_code = f.read()

a_code = a_code.replace(
    "from collector import collect_past_races, collect_upcoming_races",
    "from collector import collect_past_races, collect_past_days, collect_upcoming_races"
).replace(
    'add_n = st.number_input("確定レース追加取得数（最大1年分）", 10, 2000, 100, 50)',
    'add_days = st.number_input("取得する過去日数（日分・最大365日）", 1, 365, 7, 1)'
).replace(
    'collect_past_races(int(add_n)); st.cache_data.clear()',
    'collect_past_days(int(add_days)); st.cache_data.clear()'
)

with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(a_code)

import sqlite3
from external_sites import fetch_external_predictions_for_date
conn = sqlite3.connect("data/keirin_ai_lab.db")
past_dates = [r[0] for r in conn.execute("SELECT DISTINCT race_date FROM races WHERE race_date < '2026-12-17' ORDER BY race_date DESC").fetchall()]
conn.close()
for pd_str in past_dates:
    fetch_external_predictions_for_date(pd_str)
print("全過去日の4社予想データ補完＆日数ベース収集への切り替え完了！")
