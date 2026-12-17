import re, time, sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests
from bs4 import BeautifulSoup

DB_PATH = Path("data/keirin_ai_lab.db")
JST = timezone(timedelta(hours=9))
BASE_DOMAIN = "https://" + "keirin.kdreams.jp"

def make_session():
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KEIRIN_AI_LAB/1.0"})
    return s

def to_int(v):
    m = re.search(r"-?\d+", str(v).replace(",", "")) if v else None
    return int(m.group()) if m else None

def to_float(v):
    m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", "")) if v else None
    return float(m.group()) if m else None

def parse_rider(raw):
    c = re.sub(r"\s+", " ", raw).strip()
    m = re.search(r"/(\d{2})/(\d+)$", c)
    age = int(m.group(1)) if m else None
    pre = c[:m.start()] if m else c
    pm = re.search(r"(北海道|青\s*森|岩\s*手|宮\s*城|秋\s*田|山\s*形|福\s*島|茨\s*城|栃\s*木|群\s*馬|埼\s*玉|千\s*葉|東\s*京|神奈川|新\s*潟|富\s*山|石\s*川|福\s*井|山\s*梨|長\s*野|岐\s*阜|静\s*岡|愛\s*知|三\s*重|滋\s*賀|京\s*都|大\s*阪|兵\s*庫|奈\s*良|和歌山|鳥\s*取|島\s*根|岡\s*山|広\s*島|山\s*口|徳\s*島|香\s*川|愛\s*媛|高\s*知|福\s*岡|佐\s*賀|長\s*崎|熊\s*本|大\s*分|宮\s*崎|鹿児島|沖\s*縄)$", pre)
    pref = re.sub(r"\s+", "", pm.group(1)) if pm else ""
    name = pre[:pm.start()].strip() if pm else pre.strip()
    return name, age, pref

def parse_payouts_fast(soup):
    out = []
    pat = re.compile(r"([1-9][-=][1-9](?:[-=][1-9])?)([\d,]+)円")
    for tbl in soup.find_all("table"):
        txt = re.sub(r"\s+", "", tbl.get_text())
        if "円" in txt and ("2車" in txt or "3連" in txt) and ("=" in txt or "-" in txt):
            rows = tbl.find_all("tr")
            if len(rows) >= 2:
                r0_hits = [[(m.group(1), int(m.group(2).replace(",", ""))) for m in pat.finditer(re.sub(r"\s+", "", c.get_text()))] for c in rows[0].find_all(["th", "td"])]
                r0_hits = [h for h in r0_hits if h]
                r1_hits = [[(m.group(1), int(m.group(2).replace(",", ""))) for m in pat.finditer(re.sub(r"\s+", "", c.get_text()))] for c in rows[1].find_all(["th", "td"])]
                r1_hits = [h for h in r1_hits if h]
                r0_labels = ["2車複", "3連複", "ワイド"] if len(r0_hits) == 3 else ["2枠複", "2車複", "3連複", "ワイド"]
                r1_labels = ["2車単", "3連単"] if len(r1_hits) == 2 else ["2枠単", "2車単", "3連単"]
                for bt, items in zip(r0_labels, r0_hits):
                    for cb, am in items: out.append((bt, cb, am))
                for bt, items in zip(r1_labels, r1_hits):
                    for cb, am in items: out.append((bt, cb, am))
            if out: break
    return out

def fetch_and_parse_worker(args):
    clean_url, allow_unconfirmed = args
    time.sleep(0.25)
    s = make_session()
    target_url = clean_url if allow_unconfirmed else (clean_url + "?pageType=showResult")
    try:
        r = s.get(target_url, timeout=15)
        r.raise_for_status()
        r.encoding = r.apparent_encoding
        soup = BeautifulSoup(r.text, "lxml")
    except Exception:
        return None

    title = soup.title.get_text(strip=True) if soup.title else ""
    mv = re.search(r"^(.+?)競輪", title)
    mr = re.search(r"(\d{1,2})R\s*([^\|]+)", title)
    md = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", title)
    if not (mv and mr and md): return None
    velo, rnum, rgrade = mv.group(1), int(mr.group(1)), mr.group(2).strip()
    rdate = f"{int(md.group(1)):04d}-{int(md.group(2)):02d}-{int(md.group(3)):02d}"
    tables = soup.find_all("table")
    if not tables: return None

    res_map = {}
    for tbl in tables:
        tr0 = tbl.find("tr")
        if tr0 and "着順" in re.sub(r"\s+", "", tr0.get_text()) and "車番" in re.sub(r"\s+", "", tr0.get_text()):
            for tr in tbl.find_all("tr")[1:]:
                tds = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
                if len(tds) >= 4:
                    rk, cn = to_int(tds[1]), to_int(tds[2])
                    tk = tds[6].strip() if len(tds) > 6 and tds[6].strip() else None
                    if cn and rk: res_map[cn] = (rk, tk)
            break

    if not res_map and not allow_unconfirmed: return None

    entries = []
    for tr in tables[0].find_all("tr")[2:]:
        cols = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
        ni = next((i for i, v in enumerate(cols) if re.search(r"/\d{2}/\d+$", re.sub(r"\s+", " ", v))), None)
        if ni is None or ni < 1: continue
        cn = to_int(cols[ni - 1])
        if not cn or not (1 <= cn <= 9): continue
        mark_sym = cols[0].strip() if cols[0].strip() in ["◎", "○", "▲", "△", "×", "注"] else "-"
        rname, age, pref = parse_rider(cols[ni])
        rk, tk = res_map.get(cn, (None, None))
        rem = f"印:{mark_sym},府県:{pref},脚質:{cols[ni+2] if len(cols)>ni+2 else ''},逃:{to_int(cols[ni+7]) if len(cols)>ni+7 else 0},捲:{to_int(cols[ni+8]) if len(cols)>ni+8 else 0},差:{to_int(cols[ni+9]) if len(cols)>ni+9 else 0},マ:{to_int(cols[ni+10]) if len(cols)>ni+10 else 0}"
        entries.append((cn, rname, cols[ni+1] if len(cols)>ni+1 else None, age, to_float(cols[ni+4]) if len(cols)>ni+4 else None, to_float(cols[-3]), to_float(cols[-2]), to_float(cols[-1]), to_float(cols[ni+3]) if len(cols)>ni+3 else None, rk, tk, rem))
    if len(entries) < 5: return None

    lpred = None
    for el in soup.find_all(["div", "dl", "p", "table"]):
        t_el = el.get_text(" ", strip=True)
        if ("並び予想" in t_el or "周回予想" in t_el) and "←" in t_el and len(t_el) < 150:
            raw_h = re.sub(r"(<span[^>]*>|&nbsp;\s*&nbsp;|　)", " / ", str(el), flags=re.I)
            clean_t = BeautifulSoup(raw_h, "lxml").get_text(" ", strip=True)
            m_l = re.search(r"←\s*([1-9\s/\-]+)", clean_t)
            if m_l:
                parts = [re.sub(r"\s+", "-", p.strip()) for p in m_l.group(1).split("/") if re.sub(r"\s+", "", p)]
                lpred = "← " + " / ".join(parts)
                break

    m_dist = re.search(r"(\d{4})m", soup.get_text(" ", strip=True))
    dist = int(m_dist.group(1)) if m_dist else None
    payouts = parse_payouts_fast(soup)
    odds_list = []
    for tbl in tables:
        if len(tbl.find_all("tr")) < 5: continue
        hdr_txt = re.sub(r"\s+", "", tbl.get_text())
        prev_el = tbl.find_previous(["h2", "h3", "h4", "div", "p"])
        prev_txt = re.sub(r"\s+", "", prev_el.get_text()) if prev_el else ""
        context_txt = hdr_txt[:40] + prev_txt[:40]
        if "ワイド" in context_txt or "2車単" in context_txt or "3連単" in context_txt:
            continue
        is_3f = "3連複" in context_txt
        is_2f = "2車複" in context_txt
        if not (is_3f or is_2f):
            continue
        for r in tbl.find_all("tr"):
            tds = [re.sub(r"\s+", "", col.get_text()) for col in r.find_all(["th", "td"])]
            for cell in tds:
                if is_3f:
                    m3 = re.match(r"^([1-9]=[1-9]=[1-9])(\d+\.\d+)$", cell)
                    if m3 and 1.0 <= float(m3.group(2)) < 9000:
                        odds_list.append(("3連複オッズ", m3.group(1), int(round(float(m3.group(2))*100))))
                if is_2f:
                    m2 = re.match(r"^([1-9]=[1-9])(\d+\.\d+)$", cell)
                    if m2 and 1.0 <= float(m2.group(2)) < 9000:
                        odds_list.append(("2車複オッズ", m2.group(1), int(round(float(m2.group(2))*100))))

    return (clean_url, rdate, velo, rnum, rgrade, dist, lpred, entries, payouts, odds_list)
def save_parsed_batch(parsed_items, conn):
    cur = conn.cursor()
    saved = 0
    for item in parsed_items:
        if not item: continue
        clean_url, rdate, velo, rnum, rgrade, dist, lpred, entries, payouts, odds_list = item
        existing = cur.execute("SELECT race_id FROM races WHERE source_url=?", (clean_url,)).fetchone()
        if existing:
            rid = existing[0]
            for e in entries:
                cur.execute("UPDATE entries SET finish_rank=COALESCE(?,finish_rank), winning_trick=COALESCE(?,winning_trick), remark=? WHERE race_id=? AND car_number=?", (e[9], e[10], e[11], rid, e[0]))
        else:
            cur.execute("INSERT INTO races(race_date,velodrome_name,race_number,race_grade,distance,line_formation_pred,is_line_confirmed,source_url,fetched_at) VALUES(?,?,?,?,?,?,?,?,?)", (rdate, velo, rnum, rgrade, dist, lpred, 1 if lpred else 0, clean_url, datetime.now(JST).isoformat(timespec="seconds")))
            rid = cur.lastrowid
            for e in entries:
                cur.execute("INSERT INTO entries(race_id,car_number,rider_name,rider_class,age,competition_score,win_rate,quinella_rate,trio_rate,gear_ratio,finish_rank,winning_trick,remark) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (rid, *e))
        for bt, cb, am in payouts + odds_list:
            cur.execute("INSERT OR REPLACE INTO payouts(race_id,bet_type,combination,payout_amount) VALUES(?,?,?,?)", (rid, bt, cb, am))
        saved += 1
    conn.commit()
    return saved

def collect_past_days(days: int = 7):
    from external_sites import fetch_external_predictions_for_date
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    s = make_session()
    total_saved = 0
    for d in range(0, days + 1):
        dt = datetime.now(JST) - timedelta(days=d)
        date_str = dt.strftime("%Y-%m-%d")
        try:
            r = s.get(f"{BASE_DOMAIN}/raceresult/{dt.strftime('%Y/%m/%d')}/", timeout=15)
            r.encoding = r.apparent_encoding
            soup = BeautifulSoup(r.text, "lxml")
        except Exception:
            continue
        urls = list(dict.fromkeys([(h if h.startswith("http") else BASE_DOMAIN+h).split("?")[0].rstrip("/")+"/" for a in soup.find_all("a", href=True) for h in [a["href"]] if "/racedetail/" in h and re.search(r"/\d{16}/?$", h.split("?")[0])]))
        todo = []
        for u in urls:
            ex = cur.execute("SELECT race_id FROM races WHERE source_url=?", (u,)).fetchone()
            if ex:
                has_res = cur.execute("SELECT 1 FROM entries WHERE race_id=? AND finish_rank IS NOT NULL LIMIT 1", (ex[0],)).fetchone()
                has_pay = cur.execute("SELECT 1 FROM payouts WHERE race_id=? AND bet_type='3連複' LIMIT 1", (ex[0],)).fetchone()
                if has_res and has_pay: continue
            todo.append((u, False))
        if todo:
            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(fetch_and_parse_worker, todo))
            saved = save_parsed_batch(results, conn)
            total_saved += saved
            print(f"[高速収集] {date_str}: {saved}レース保存")
        fetch_external_predictions_for_date(date_str)
    conn.close()
    print(f"過去{days}日分の高速収集完了！ 合計保存: {total_saved}レース")
    return total_saved

def collect_upcoming_races(max_races=200):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    s = make_session()
    total_saved = 0
    for day_offset in [0, 1]:
        dt = datetime.now(JST) + timedelta(days=day_offset)
        d_compact = dt.strftime("%Y%m%d")
        base_u = f"{BASE_DOMAIN}/racecard/{dt.strftime('%Y/%m/%d')}/"
        try:
            r = s.get(base_u, timeout=15)
            r.encoding = r.apparent_encoding
            soup = BeautifulSoup(r.text, "lxml")
        except Exception:
            continue
        v_urls, r_urls = set(), set()
        for a in soup.find_all("a", href=True):
            fu = (a["href"] if a["href"].startswith("http") else BASE_DOMAIN + a["href"]).split("?")[0].rstrip("/") + "/"
            if re.search(r"/racedetail/\d{16}/$", fu): r_urls.add(fu)
            elif re.search(r"/racecard/\d{2}/\d{12}/$", fu): v_urls.add(fu)
        for vu in sorted(v_urls):
            try:
                time.sleep(0.2)
                rv = s.get(vu, timeout=15)
                rv.encoding = rv.apparent_encoding
                sv = BeautifulSoup(rv.text, "lxml")
                for a in sv.find_all("a", href=True):
                    if re.search(r"/racedetail/\d{16}/$", a["href"].split("?")[0].rstrip("/") + "/"):
                        r_urls.add((a["href"] if a["href"].startswith("http") else BASE_DOMAIN + a["href"]).split("?")[0].rstrip("/") + "/")
            except Exception:
                pass
        todo = []
        for u in sorted(r_urls)[:max_races]:
            ex = cur.execute("SELECT race_id FROM races WHERE source_url=?", (u,)).fetchone()
            if ex and cur.execute("SELECT 1 FROM entries WHERE race_id=? AND finish_rank IS NOT NULL LIMIT 1", (ex[0],)).fetchone():
                continue
            todo.append((u, True))
        if todo:
            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(fetch_and_parse_worker, todo))
            total_saved += save_parsed_batch(results, conn)
    conn.close()
    return total_saved
