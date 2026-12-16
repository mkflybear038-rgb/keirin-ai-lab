import time, sqlite3, requests
from bs4 import BeautifulSoup

conn = sqlite3.connect("data/keirin_ai_lab.db")
base_url = conn.execute("SELECT source_url FROM races WHERE race_id = 1").fetchone()[0]
conn.close()

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KEIRIN_AI_LAB_Research/1.0"}
time.sleep(1.5)
res = requests.get(base_url + "?pageType=result", headers=HEADERS, timeout=15)
res.encoding = res.apparent_encoding
soup = BeautifulSoup(res.text, "lxml")

for idx, tbl in enumerate(soup.find_all("table")[34:], start=34):
    print(f"=== Table {idx} ===")
    for r in tbl.find_all("tr")[:8]:
        print(" ", [c.get_text(" ", strip=True) for c in r.find_all(["th", "td"])])
