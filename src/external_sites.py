import re, time, sqlite3, warnings
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
DB_PATH = "data/keirin_ai_lab.db"
session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KEIRIN_AI_LAB/1.0"})

# 競輪場名 -> 場コード(2桁) マッピング
VELO_CODE = {
    "函館": "11", "青森": "12", "いわき平": "13", "弥彦": "21", "前橋": "22", "取手": "23",
    "宇都宮": "24", "大宮": "25", "西武園": "26", "京王閣": "27", "立川": "28", "松戸": "31",
    "千葉": "32", "川崎": "34", "平塚": "35", "小田原": "36", "伊東": "37", "静岡": "38",
    "名古屋": "42", "岐阜": "43", "大垣": "44", "豊橋": "45", "富山": "46", "松阪": "47",
    "四日市": "48", "福井": "51", "奈良": "53", "向日町": "54", "和歌山": "55", "岸和田": "56",
    "玉野": "61", "広島": "62", "防府": "63", "高松": "71", "小松島": "73", "高知": "74",
    "松山": "75", "小倉": "81", "久留米": "83", "武雄": "84", "佐世保": "85", "別府": "86", "熊本": "87"
}

def fetch_external_predictions_for_date(race_date: str):
    # race_date: "YYYY-MM-DD"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    velos = [r[0] for r in cur.execute("SELECT DISTINCT velodrome_name FROM races WHERE race_date=?", (race_date,)).fetchall()]
    ymd_compact = race_date.replace("-", "")
    updated_races = 0

    for velo in velos:
        code = VELO_CODE.get(velo)
        if not code: continue

        # 1. オッズパークAI予想 (1場まとめて取得)
        op_data = {}  # {rnum: {"stars": "★★★", "cars": {cn: (teki, kaishu, ana)}}}
        try:
            time.sleep(0.5)
            u_op = "https://" + "www.oddspark" + f".com/keirin/yosou/ai/RaceList.do?race_date={ymd_compact}&jo_code={code}"
            s_op = BeautifulSoup(session.get(u_op, timeout=15).content, "lxml")
            r_idx = 0
            for tbl in s_op.find_all("table"):
                tr0 = tbl.find("tr")
                if not tr0: continue
                h_txt = "".join(tr0.get_text().split())
                if "車番" in h_txt and "AI予想印" in h_txt:
                    r_idx += 1
                    m_star = re.search(r"(★+)", h_txt)
                    stars = m_star.group(1) if m_star else ""
                    op_data[r_idx] = {"stars": stars, "cars": {}}
                    for tr in tbl.find_all("tr")[2:]:
                        tds = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
                        if len(tds) >= 7 and tds[0].isdigit():
                            cn = int(tds[0])
                            op_data[r_idx]["cars"][cn] = (tds[4] or "-", tds[5] or "-", tds[6] or "-", tds[3] or "")
        except Exception:
            pass

        # 2. チャリロト予想 (1場まとめて取得)
        ch_data = {}  # {rnum: {cn: mark}}
        try:
            time.sleep(0.5)
            u_ch = "https://" + "www.chariloto" + f".com/keirin/predictions/{race_date}/{code}/detail"
            s_ch = BeautifulSoup(session.get(u_ch, timeout=15).content, "lxml")
            cur_r = None
            for tbl in s_ch.find_all("table"):
                tr0 = tbl.find("tr")
                if not tr0: continue
                h_txt = "".join(tr0.get_text().split())
                if "レース" in h_txt and "予想" in h_txt and "車番" in h_txt:
                    for tr in tbl.find_all("tr")[1:]:
                        tds = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
                        if len(tds) >= 4:
                            if tds[0].endswith("R") and tds[0][:-1].isdigit():
                                cur_r = int(tds[0][:-1])
                                ch_data.setdefault(cur_r, {})
                                mk, cn_s = tds[1], tds[3]
                            elif cur_r and tds[2].isdigit():
                                mk, cn_s = tds[0], tds[2]
                            else:
                                continue
                            if cn_s.isdigit():
                                ch_data[cur_r][int(cn_s)] = mk if mk in ["◎", "○", "▲", "△", "×", "注"] else "-"
        except Exception:
            pass

        # DBの該当レースへ追記保存
        race_rows = cur.execute("SELECT race_id, race_number FROM races WHERE race_date=? AND velodrome_name=?", (race_date, velo)).fetchall()
        for rid, rnum in race_rows:
            op_info = op_data.get(rnum, {"stars": "", "cars": {}})
            ch_cars = ch_data.get(rnum, {})
            if not op_info["cars"] and not ch_cars:
                continue
            entries = cur.execute("SELECT entry_id, car_number, remark FROM entries WHERE race_id=?", (rid,)).fetchall()
            for eid, cn, rem in entries:
                base_rem = re.sub(r",府県:[^,]*|,OP印:[^,]*|,OP回:[^,]*|,OP穴:[^,]*|,OP星:[^,]*|,CH印:[^,]*", "", rem or "")
                t_mk, k_mk, a_mk, pref_s = op_info["cars"].get(cn, ("-", "-", "-", ""))
                ch_mk = ch_cars.get(cn, "-")
                new_rem = f"{base_rem},府県:{pref_s},OP印:{t_mk},OP回:{k_mk},OP穴:{a_mk},OP星:{op_info['stars']},CH印:{ch_mk}"
                cur.execute("UPDATE entries SET remark=? WHERE entry_id=?", (new_rem, eid))
            updated_races += 1

    conn.commit()
    conn.close()
    print(f"[{race_date}] オッズパークAI＆チャリロト予想の統合完了: {updated_races}レース")
    return updated_races

if __name__ == "__main__":
    fetch_external_predictions_for_date("2026-12-17")
