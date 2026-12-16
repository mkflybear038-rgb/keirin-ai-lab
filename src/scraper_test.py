import time
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KEIRIN_AI_LAB_Research/1.0"
}

def inspect_real_race():
    base_url = "https://kdreams.jp"
    time.sleep(1.5)
    res = requests.get(base_url, headers=HEADERS, timeout=15)
    res.encoding = res.apparent_encoding
    soup = BeautifulSoup(res.text, "lxml")

    detail_url = None
    for a in soup.find_all("a", href=True):
        if "/racedetail/" in a["href"]:
            href = a["href"].split("?")[0]
            detail_url = href if href.startswith("http") else f"https://kdreams.jp{href}"
            break

    if not detail_url:
        print("詳細URLが見つかりませんでした")
        return

    print(f"アクセス中: {detail_url}")
    time.sleep(1.5)
    res2 = requests.get(detail_url, headers=HEADERS, timeout=15)
    res2.encoding = res2.apparent_encoding
    soup2 = BeautifulSoup(res2.text, "lxml")

    print("タイトル:", soup2.title.get_text(strip=True) if soup2.title else "")
    tables = soup2.find_all("table")
    print(f"テーブル総数: {len(tables)}個")
    for idx, tbl in enumerate(tables):
        rows = tbl.find_all("tr")
        r0 = " | ".join([c.get_text(strip=True) for c in rows[0].find_all(["th", "td"])]) if rows else ""
        r1 = " | ".join([c.get_text(strip=True) for c in rows[1].find_all(["th", "td"])]) if len(rows) > 1 else ""
        print(f"--- Table {idx} (行数: {len(rows)}) ---")
        print("  1行目:", r0[:100])
        print("  2行目:", r1[:100])

if __name__ == "__main__":
    inspect_real_race()
