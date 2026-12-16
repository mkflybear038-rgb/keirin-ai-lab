import sqlite3, sys
sys.path.append("src")
import collector

day_soup = collector.fetch_soup(collector.BASE_DOMAIN + "/raceresult/2026/12/16/")
links = [a["href"] for a in day_soup.find_all("a", href=True) if "/racedetail/" in a["href"]]
print("検出リンク例:", links[0] if links else "なし")

if links:
    u = links[0].split("?")[0]
    if not u.startswith("http"):
        u = collector.BASE_DOMAIN + u
    soup = collector.fetch_soup(u + "?pageType=showResult")
    print("タイトル:", soup.title.text if soup.title else "なし")
    tables = soup.find_all("table")
    print("テーブル数:", len(tables))
    for i, t in enumerate(tables):
        txt = "".join(t.get_text().split())
        if "着順" in txt and "車番" in txt:
            print(f"結果候補Table {i}の1行目:", [c.get_text(strip=True) for c in t.find("tr").find_all(["th", "td"])])
