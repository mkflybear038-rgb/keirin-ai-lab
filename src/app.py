import re, pickle, sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st
from features import build_dataset
from train_models import train_and_validate
from collector import collect_past_days, collect_upcoming_races
from external_sites import fetch_external_predictions_for_date

DB_PATH = Path("data/keirin_ai_lab.db")
MODEL_PATH = Path("models/best_model.pkl")
JST = timezone(timedelta(hours=9))
st.set_page_config(page_title="KEIRIN AI LAB", page_icon="🚴", layout="wide")

CAR_COLORS = {
    1: ("#FFFFFF", "#111111", "#CCCCCC"), 2: ("#222222", "#FFFFFF", "#222222"),
    3: ("#E60012", "#FFFFFF", "#E60012"), 4: ("#0068B7", "#FFFFFF", "#0068B7"),
    5: ("#FFD900", "#111111", "#E6C200"), 6: ("#009944", "#FFFFFF", "#009944"),
    7: ("#F39800", "#FFFFFF", "#F39800"), 8: ("#F19EC2", "#111111", "#F19EC2"),
    9: ("#8F4199", "#FFFFFF", "#8F4199")
}
CAR_BADGE = {1:"⬜1", 2:"⬛2", 3:"🟥3", 4:"🟦4", 5:"🟨5", 6:"🟩6", 7:"🟧7", 8:"🩷8", 9:"🟪9"}

def car_html(cn: int) -> str:
    bg, fg, bd = CAR_COLORS.get(int(cn), ("#EEEEEE", "#111111", "#CCCCCC"))
    return f'<span style="display:inline-block;background:{bg};color:{fg};border:1px solid {bd};border-radius:6px;padding:1px 7px;font-weight:bold;font-size:13px;margin-right:3px;">{int(cn)}</span>'

PREF_REGION = {
    "北海道":"北日本","青森":"北日本","岩手":"北日本","宮城":"北日本","秋田":"北日本","山形":"北日本","福島":"北日本",
    "茨城":"関東","栃木":"関東","群馬":"関東","埼玉":"関東","東京":"関東","新潟":"関東","山梨":"関東","長野":"関東",
    "千葉":"南関","神奈川":"南関","静岡":"南関",
    "富山":"中部","石川":"中部","福井":"中部","岐阜":"中部","愛知":"中部","三重":"中部",
    "滋賀":"近畿","京都":"近畿","大阪":"近畿","兵庫":"近畿","奈良":"近畿","和歌山":"近畿",
    "鳥取":"中国","島根":"中国","岡山":"中国","広島":"中国","山口":"中国",
    "徳島":"四国","香川":"四国","愛媛":"四国","高知":"四国",
    "福岡":"九州","佐賀":"九州","長崎":"九州","熊本":"九州","大分":"九州","宮崎":"九州","鹿児島":"九州","沖縄":"九州"
}

def get_car_regions(race_id: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT car_number, remark FROM entries WHERE race_id=?", (int(race_id),)).fetchall()
    conn.close()
    res = {}
    for cn, rem in rows:
        pref, reg = "", ""
        m_p = re.search(r"府県:([^,]*)", str(rem))
        if m_p and m_p.group(1):
            pref = m_p.group(1).strip()
            reg = PREF_REGION.get(pref, "")
        if not pref:
            for p, r in PREF_REGION.items():
                if p in str(rem):
                    pref, reg = p, r; break
        res[int(cn)] = (pref[:2] if pref and pref != "北海道" else ("北海" if pref == "北海道" else ""), reg)
    return res

def _auto_build_regional_lines(rdf_sub: pd.DataFrame, car_regs: dict) -> list:
    ordered = rdf_sub.sort_values("car_number")["car_number"].astype(int).tolist()
    if rdf_sub.empty:
        return [[c] for c in ordered]
    grades = "".join(str(x) for x in rdf_sub.get("race_grade", pd.Series(dtype=str)).dropna().unique())
    rclasses = "".join(str(x) for x in rdf_sub.get("rider_class", pd.Series(dtype=str)).dropna().unique())
    if "L" in grades or "L" in rclasses:
        return [[c] for c in ordered]
    if (not car_regs or not any(v[1] for v in car_regs.values())) and "race_id" in rdf_sub.columns:
        rid = int(rdf_sub["race_id"].iloc[0])
        car_regs = get_car_regions(rid)
    AREA_BLOCK = {
        "北日本": "北日本",
        "関東": "関東・南関", "南関": "関東・南関",
        "中部": "中部・近畿", "近畿": "中部・近畿",
        "中国": "中四国", "四国": "中四国",
        "九州": "九州"
    }
    buckets = {}
    cn_blk = {}
    for _, row in rdf_sub.iterrows():
        cn = int(row["car_number"])
        pref, reg = car_regs.get(cn, ("", "")) if isinstance(car_regs, dict) else ("", "")
        rem = str(row.get("remark", ""))
        if not reg and pref:
            reg = PREF_REGION.get(pref, "")
        if not reg:
            m_p = re.search(r"府県:([^,、\s]+)", rem)
            if m_p:
                reg = PREF_REGION.get(m_p.group(1).strip(), "")
            if not reg:
                for p, r in PREF_REGION.items():
                    if p in rem:
                        reg = r
                        break
        blk = AREA_BLOCK.get(reg, reg if reg else f"SINGLE_{cn}")
        cn_blk[cn] = blk
        style_rank = 0 if "脚質:逃" in rem else (1 if "脚質:両" in rem else 2)
        score = float(row.get("competition_score", 0) or 0)
        buckets.setdefault(blk, []).append((style_rank, -score, cn))
    groups = []
    for blk in list(dict.fromkeys([cn_blk.get(c, f"SINGLE_{c}") for c in ordered])):
        members = sorted(buckets.get(blk, []))
        cns = [m[2] for m in members]
        if len(cns) <= 4:
            groups.append(cns)
        else:
            groups.append(cns[:3])
            groups.append(cns[3:])
    return groups if groups else [[c] for c in ordered]

def split_smart_lines(line_str: str, rdf_sub: pd.DataFrame, car_regs: dict) -> list:
    total_cars = len(rdf_sub)
    if not line_str or not isinstance(line_str, str) or line_str.strip() in ("", "-", "None", "nan") or "単騎" in line_str or "車" in line_str:
        return _auto_build_regional_lines(rdf_sub, car_regs)
    cleaned = line_str.replace("←", "").strip()
    if "/" in cleaned:
        groups = []
        for g in cleaned.split("/"):
            nums = [int(x) for x in re.findall(r"([1-9])", g)]
            if nums:
                groups.append(nums)
        if groups:
            flat_cnt = sum(len(g) for g in groups)
            if flat_cnt < total_cars or (len(groups) > 1 and all(len(g) == 1 for g in groups)):
                return _auto_build_regional_lines(rdf_sub, car_regs)
            return groups
    return _auto_build_regional_lines(rdf_sub, car_regs)

    # 地区グループ（隣り合う地区も連携しやすいブロックとして判定）
    AREA_BLOCK = {"北日本":"北日本", "関東":"関東・南関", "南関":"関東・南関", "中部":"中部・近畿", "近畿":"中部・近畿", "中国":"中四国", "四国":"中四国", "九州":"九州"}
    groups, cur = [], [nums[0]]
    for n in nums[1:]:
        prev_reg = car_regs.get(cur[-1], ("", ""))[1]
        curr_reg = car_regs.get(n, ("", ""))[1]
        b_prev = AREA_BLOCK.get(prev_reg, prev_reg)
        b_curr = AREA_BLOCK.get(curr_reg, curr_reg)
        if b_prev and b_prev == b_curr and len(cur) < 4:
            cur.append(n)
        else:
            groups.append(cur)
            cur = [n]
    if cur: groups.append(cur)
    return groups

def build_rich_line_display(line_str: str, rdf_sub: pd.DataFrame, car_regs: dict, as_html: bool = True):
    groups = split_smart_lines(line_str, rdf_sub, car_regs)
    score_map = dict(zip(rdf_sub["car_number"].astype(int), rdf_sub["competition_score"].fillna(0)))
    role_map = {}
    rendered_groups = []

    for grp in groups:
        ace_cn = max(grp, key=lambda c: score_map.get(c, 0))
        regs = list(dict.fromkeys([car_regs.get(c, ("", ""))[1] for c in grp if car_regs.get(c, ("", ""))[1]]))
        reg_label = "・".join(regs[:2]) if regs else "単騎"

        if len(grp) == 1:
            c = grp[0]
            role_map[c] = "単騎（単独）"
            if as_html:
                rendered_groups.append(f'{car_html(c)}<small>({car_regs.get(c,("",""))[0]})</small> <span style="background:#E5E7EB;color:#111827;border-radius:4px;padding:1px 5px;font-size:11px;">単騎</span>')
            else:
                rendered_groups.append(f"{c}({car_regs.get(c,('',''))[0]})[単騎]")
        else:
            pos_names = ["先頭", "番手", "3番手", "4番手"]
            m_html, m_txt = [], []
            for idx, c in enumerate(grp):
                mates = "・".join(f"{m}番" for m in grp if m != c)
                p_str = pos_names[idx] if idx < len(pos_names) else f"{idx+1}番手"
                ace_tag = " 👑エース" if c == ace_cn else ""
                role_map[c] = f"{p_str}{ace_tag}（{mates}と連携）"
                if as_html:
                    crown = '<span style="color:#D97706;font-weight:bold;">👑エース</span>' if c == ace_cn else f'<small style="color:#4B5563;">({p_str})</small>'
                    m_html.append(f'{car_html(c)}<small>({car_regs.get(c,("",""))[0]})</small>{crown}')
                else:
                    m_txt.append(f"{c}{'(👑)' if c==ace_cn else ''}")
            if as_html:
                rendered_groups.append(f'<span style="background:#DBEAFE;color:#1E3A8A;border-radius:4px;padding:1px 5px;font-size:11px;font-weight:bold;margin-right:3px;">{reg_label}{len(grp)}車</span>' + " － ".join(m_html))
            else:
                rendered_groups.append(f"[{reg_label}{len(grp)}車]" + "-".join(m_txt))

    sep = " &nbsp;<b>／</b>&nbsp; " if as_html else " / "
    disp_str = ("← " + sep.join(rendered_groups)) if rendered_groups else "-"
    return disp_str, role_map

def format_line_with_region(line_str: str, car_regs: dict = None, as_html: bool = True) -> str:
    if not line_str or not isinstance(line_str, str):
        return '<span style="color:#888;">並び未確定</span>' if as_html else "-"
    cleaned = line_str.replace("←", "").strip()
    groups = [g.strip() for g in cleaned.split("/") if g.strip()] if "/" in cleaned else [cleaned]
    out = []
    for g in groups:
        nums = [int(x) for x in re.findall(r"([1-9])", g)]
        if not nums: continue
        regs = list(dict.fromkeys([car_regs.get(n, "") for n in nums if car_regs and car_regs.get(n)]))
        r_tag = f"({'・'.join(regs[:2])})" if regs else ""
        if as_html:
            out.append("-".join(car_html(n) for n in nums) + f'<small style="color:#1F2937;font-weight:bold;">{r_tag}</small>')
        else:
            out.append("-".join(str(n) for n in nums) + r_tag)
    sep = " &nbsp;／&nbsp; " if as_html else " / "
    return ("← " + sep.join(out)) if out else (line_str if not as_html else str(line_str))

def line_html(line_str: str) -> str:
    if not line_str or not isinstance(line_str, str):
        return '<span style="color:#888;">並びデータなし</span>'
    cleaned = line_str.replace("←", "").strip()
    groups = [g.strip() for g in cleaned.split("/") if g.strip()] if "/" in cleaned else [cleaned]
    rendered = []
    for g in groups:
        nums = [int(x) for x in re.findall(r"([1-9])", g)]
        if nums:
            rendered.append("-".join(car_html(n) for n in nums))
    return "← " + " &nbsp;／&nbsp; ".join(rendered) if rendered else line_str

def combo_html(comb_str: str) -> str:
    parts = re.split(r"([=-])", str(comb_str))
    out = ""
    for p in parts:
        if p.isdigit() and int(p) in CAR_COLORS:
            out += car_html(int(p))
        else:
            out += f'<span style="font-weight:bold;margin:0 2px;">{p}</span>'
    return out

@st.cache_data(ttl=60)
def load_all_data():
    return build_dataset(only_completed=False) if DB_PATH.exists() else pd.DataFrame()

def load_payouts_and_odds(race_id):
    if not DB_PATH.exists(): return pd.DataFrame(), {}, {}
    conn = sqlite3.connect(DB_PATH)
    df_p = pd.read_sql_query("SELECT bet_type, combination, payout_amount FROM payouts WHERE race_id=?", conn, params=(int(race_id),))
    conn.close()
    o3 = {r["combination"]: r["payout_amount"]/100.0 for _, r in df_p[df_p["bet_type"]=="3連複オッズ"].iterrows()}
    o2 = {r["combination"]: r["payout_amount"]/100.0 for _, r in df_p[df_p["bet_type"]=="2車複オッズ"].iterrows()}
    df_r = df_p[~df_p["bet_type"].str.endswith("オッズ")].rename(columns={"bet_type":"賭け式", "combination":"組み合わせ", "payout_amount":"払戻金_円"})
    return df_r, o3, o2

def load_model_bundle():
    if not MODEL_PATH.exists(): return None
    with open(MODEL_PATH, "rb") as f: return pickle.load(f)

def get_tag(rem, key):
    m = re.search(rf"{key}:([^,]*)", str(rem))
    return m.group(1) if (m and m.group(1)) else "-"

def fmt_odds(comb, od, fb):
    return f"{comb} ({od[comb]:.1f}倍)" if (comb in od and od[comb] < 9000) else f"{comb} (オッズ未確定)"
def calc_3patterns_combos(rdf):
    st_len = rdf["straight_length"].iloc[0]
    rk = rdf.sort_values("pred_win_prob", ascending=False).reset_index(drop=True)
    p1, p2, p3, p4 = rk.iloc[0], rk.iloc[1], rk.iloc[2], rk.iloc[min(3, len(rk)-1)]
    p1_3f = "=".join(map(str, sorted([int(p1["car_number"]), int(p2["car_number"]), int(p3["car_number"])])))
    p1_2f = "=".join(map(str, sorted([int(p1["car_number"]), int(p2["car_number"])])))

    c_top = rdf.sort_values("bank_senko_fit" if st_len < 53.0 else "bank_sashi_fit", ascending=False).iloc[0]
    c_set = sorted(list({int(p1["car_number"]), int(c_top["car_number"]), int(p2["car_number"]), int(p3["car_number"])})[:3])
    p2_3f = "=".join(map(str, c_set))
    p2_2f = "=".join(map(str, sorted(list({int(p1["car_number"]), int(c_top["car_number"])}) if int(p1["car_number"])!=int(c_top["car_number"]) else [int(p1["car_number"]), int(p3["car_number"])])))

    op_ana = rk[rk["op_ana"] == "◎"] if "op_ana" in rk.columns else pd.DataFrame()
    ana = op_ana.iloc[0] if (not op_ana.empty and int(op_ana.iloc[0]["car_number"]) != int(p1["car_number"])) else p4
    a_set = sorted(list({int(p1["car_number"]), int(p2["car_number"]), int(ana["car_number"])}))
    if len(a_set) < 3: a_set = sorted(list({int(p1["car_number"]), int(p3["car_number"]), int(p4["car_number"])}))
    p3_3f = "=".join(map(str, a_set))
    p3_2f = "=".join(map(str, sorted([int(p1["car_number"]), int(ana["car_number"])])))
    return (p1, p2, p3, c_top, ana, st_len), (p1_2f, p1_3f), (p2_2f, p2_3f), (p3_2f, p3_3f)

def run_mc_and_3patterns(rdf, o3, o2, n_sims=1200, seed=42):
    rng = np.random.default_rng(seed)
    cars, names, pw = rdf["car_number"].values, rdf["rider_name"].values, rdf["pred_win_prob"].values
    senko, sashi = rdf["senko_power"].values, rdf["sashi_power"].values
    st_len = rdf["straight_length"].iloc[0]
    sf = (st_len - 52.0) / 30.0
    n = len(cars)
    rc, tf, nf = np.zeros((n, 3), dtype=int), {}, {}
    sc = {"先行押し切り": 0, "捲り決着": 0, "番手・追い込み差し": 0, "波乱・単騎台頭": 0}
    for _ in range(n_sims):
        pace = rng.normal(0, 0.25)
        w = np.maximum(pw * (1.0 + senko * (-sf - pace) * 0.35 + sashi * (sf + pace) * 0.35), 1e-4)
        od = rng.choice(n, size=min(3, n), replace=False, p=w / w.sum())
        for p, idx in enumerate(od): rc[idx, p] += 1
        if len(od) >= 2:
            c2 = "=".join(map(str, sorted([cars[od[0]], cars[od[1]]])))
            nf[c2] = nf.get(c2, 0) + 1
        if len(od) == 3:
            c3 = "=".join(map(str, sorted([cars[od[0]], cars[od[1]], cars[od[2]]])))
            tf[c3] = tf.get(c3, 0) + 1
            wi = od[0]
            if senko[wi] >= 0.6 and pace < 0: sc["先行押し切り"] += 1
            elif senko[wi] >= 0.4: sc["捲り決着"] += 1
            elif sashi[wi] >= 0.5: sc["番手・追い込み差し"] += 1
            else: sc["波乱・単騎台頭"] += 1

    sim_df = pd.DataFrame({"車番": cars, "選手名": names, "展開込_1着率(%)": np.round(rc[:,0]/n_sims*100,1), "3着以内率(%)": np.round(rc.sum(axis=1)/n_sims*100,1)})
    df_3f = pd.DataFrame([{"3連複買い目": k, "AI人気": f"{i+1}番人気", "的中確率(%)": round(v/n_sims*100,1), "オッズ": f"{o3[k]:.1f}倍" if (k in o3 and o3[k]<9000) else "オッズ未確定"} for i,(k,v) in enumerate(sorted(tf.items(), key=lambda x:x[1], reverse=True)[:8])])
    df_2f = pd.DataFrame([{"2車複買い目": k, "AI人気": f"{i+1}番人気", "的中確率(%)": round(v/n_sims*100,1), "オッズ": f"{o2[k]:.1f}倍" if (k in o2 and o2[k]<9000) else "オッズ未確定"} for i,(k,v) in enumerate(sorted(nf.items(), key=lambda x:x[1], reverse=True)[:8])])
    scen_df = pd.DataFrame([{"展開パターン": k, "発生確率(%)": round(v/n_sims*100,1)} for k,v in sc.items()])

    (p1, p2, p3, c_top, ana, st_len), (p1_2f, p1_3f), (p2_2f, p2_3f), (p3_2f, p3_3f) = calc_3patterns_combos(rdf)
    pats = pd.DataFrame([
        {"パターン": "① 本命・堅実型", "2車複": fmt_odds(p1_2f, o2, 2.5), "3連複": fmt_odds(p1_3f, o3, 5.0), "狙い・理由": f"当AI1番人気 {CAR_BADGE.get(int(p1['car_number']),'')} {p1['rider_name']} 軸の王道決着"},
        {"パターン": "② 展開・コース重視型", "2車複": fmt_odds(p2_2f, o2, 4.0), "3連複": fmt_odds(p2_3f, o3, 8.5), "狙い・理由": f"直線{st_len}m適性の高い {CAR_BADGE.get(int(c_top['car_number']),'')} {c_top['rider_name']} 絡み"},
        {"パターン": "③ 高配当・大穴狙い型", "2車複": fmt_odds(p3_2f, o2, 7.5), "3連複": fmt_odds(p3_3f, o3, 18.0), "狙い・理由": f"OP大穴◎/伏兵 {CAR_BADGE.get(int(ana['car_number']),'')} {ana['rider_name']} 絡み"}
    ])
    return sim_df, df_3f, df_2f, scen_df, pats

@st.cache_data(ttl=3600)
def run_roi_backtest(_df_comp, _bundle):
    df_comp, bundle = _df_comp, _bundle
    conn = sqlite3.connect(DB_PATH)
    pay_df = pd.read_sql_query("SELECT race_id, bet_type, combination, payout_amount FROM payouts WHERE bet_type IN ('2車複', '3連複')", conn)
    conn.close()
    if pay_df.empty: return pd.DataFrame()
    sub = df_comp[df_comp["race_id"].isin(set(pay_df["race_id"].unique()))].copy()
    if sub.empty: return pd.DataFrame()
    pay_2f = {(r["race_id"], r["combination"]): r["payout_amount"] for _, r in pay_df[pay_df["bet_type"]=="2車複"].iterrows()}
    pay_3f = {(r["race_id"], r["combination"]): r["payout_amount"] for _, r in pay_df[pay_df["bet_type"]=="3連複"].iterrows()}
    sa, sb, sc = [0,0,0], [0,0,0], [0,0,0]
    sub = sub.sort_values(["race_id", "car_number"]).copy()
    sub["raw_pw"] = bundle["model_win"].predict_proba(sub[bundle["feature_cols"]])[:, 1]
    sub["pred_win_prob"] = sub["raw_pw"] / sub.groupby("race_id")["raw_pw"].transform("sum")
    for rid, g in sub.groupby("race_id", sort=False):
        if len(g) < 3: continue
        _, (p1_2f, p1_3f), (p2_2f, p2_3f), (p3_2f, p3_3f) = calc_3patterns_combos(g)
        sa[0] += 1
        if (rid, p1_2f) in pay_2f: sa[1] += 1; sa[2] += pay_2f[(rid, p1_2f)]
        sb[0] += 1
        if (rid, p1_3f) in pay_3f: sb[1] += 1; sb[2] += pay_3f[(rid, p1_3f)]
        sc[0] += 1
        won = sum(pay_3f.get((rid, cb), 0) for cb in list(dict.fromkeys([p1_3f, p2_3f, p3_3f])))
        if won > 0: sc[1] += 1; sc[2] += won
    return pd.DataFrame([
        {"買い方戦略": "戦略A：2車複 本線1点買い (100円/R)", "対象R数": sa[0], "的中数": sa[1], "的中率(%)": round(sa[1]/max(sa[0],1)*100,1), "投資総額": f"{sa[0]*100:,}円", "払戻総額": f"{sa[2]:,}円", "回収率(ROI)": f"{sa[2]/max(sa[0]*100,1)*100:.1f}%"},
        {"買い方戦略": "戦略B：3連複 本線1点買い (100円/R)", "対象R数": sb[0], "的中数": sb[1], "的中率(%)": round(sb[1]/max(sb[0],1)*100,1), "投資総額": f"{sb[0]*100:,}円", "払戻総額": f"{sb[2]:,}円", "回収率(ROI)": f"{sb[2]/max(sb[0]*100,1)*100:.1f}%"},
        {"買い方戦略": "戦略C：3連複 3パターン買い (最大300円/R)", "対象R数": sc[0], "的中数": sc[1], "的中率(%)": round(sc[1]/max(sc[0],1)*100,1), "投資総額": f"{sc[0]*300:,}円", "払戻総額": f"{sc[2]:,}円", "回収率(ROI)": f"{sc[2]/max(sc[0]*300,1)*100:.1f}%"},
    ])
def render_mobile_race_card(r_info):
    s_bg = "#E8F5E9" if r_info["is_comp"] else "#FFF8E1"
    s_fg = "#2E7D32" if r_info["is_comp"] else "#F57F17"
    s_txt = f"🏁 終了済み（結果: {r_info['res_123']}）" if r_info["is_comp"] else "🚴 発走前（未確定）"
    pay_html = f'<div style="margin-top:6px;font-size:12px;color:#1B5E20;font-weight:bold;">💰 確定払戻: 2車複 {r_info["pay2"]} ／ 3連複 {r_info["pay3"]}</div>' if r_info["is_comp"] else ""
    kd_h = car_html(r_info['kd_c']) if r_info['kd_c'] != '-' else '-'
    op_h = car_html(r_info['op_c']) if r_info['op_c'] != '-' else '-'
    ch_h = car_html(r_info['ch_c']) if r_info['ch_c'] != '-' else '-'
    html = f"""
    <div style="border:1px solid #E0E0E0;border-radius:12px;padding:12px;margin-bottom:10px;background:#FFFFFF;color:#111827;box-shadow:0 2px 6px rgba(0,0,0,0.08);">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
        <span style="font-weight:800;font-size:16px;color:#1A237E;">{r_info['velo']} {r_info['rnum']}R <small style="color:#374151;font-weight:600;">({r_info['grade']})</small></span>
        <span style="background:{s_bg};color:{s_fg};font-weight:bold;font-size:12px;padding:2px 8px;border-radius:99px;">{s_txt}</span>
      </div>
      <div style="font-size:13px;margin-bottom:6px;">
        <b>当AI本命:</b> {car_html(r_info['ai_c'])} <b>{r_info['ai_name']}</b> ({r_info['ai_prob']:.0f}%) ｜ <span style="color:#D84315;font-weight:bold;">{r_info['judge']}</span> {r_info['star']}
      </div>
      <div style="font-size:12px;color:#111827;background:#E8EAF6;border:1px solid #C5CAE9;padding:5px 8px;border-radius:8px;margin-bottom:5px;">
        <b>🔗 並び({r_info['n_cars']}車):</b> {r_info['line_html']}
      </div>
      <div style="font-size:12px;color:#111827;background:#F3F4F6;border:1px solid #E5E7EB;padding:6px 8px;border-radius:8px;margin-bottom:6px;">
        <b>4社◎比較:</b> AI:{car_html(r_info['ai_c'])} / Kドリ:{kd_h} / OP:{op_h} / チャリ:{ch_h}
      </div>
      <div style="display:flex;justify-content:space-between;font-size:13px;padding-top:4px;border-top:1px dashed #EEE;">
        <div><b>2車複予想:</b> {combo_html(r_info['c2_s'])} <small>{"" if (r_info["is_comp"] and "未確定" in r_info["o2_txt"]) else f"({r_info['o2_txt']})"}</small></div>
        <div><b>3連複予想:</b> {combo_html(r_info['c3_s'])} <small>{"" if (r_info["is_comp"] and "未確定" in r_info["o3_txt"]) else f"({r_info['o3_txt']})"}</small></div>
      </div>
      {pay_html}
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)
def main():
    st.title("🚴 KEIRIN AI LAB")
    view_mode = st.radio("表示モード", ["📱 スマホ最適化（縦カード）", "💻 PCワイド一覧（広域表）"], horizontal=True)
    df, bundle = load_all_data(), load_model_bundle()

    with st.sidebar:
        st.header("⚙️ システム管理")
        st.metric("確定済み学習レース", f"{df[df['finish_rank'].notna()]['race_id'].nunique() if not df.empty else 0} R")
        st.metric("予定（未確定）レース", f"{df[df['finish_rank'].isna()]['race_id'].nunique() if not df.empty else 0} R")
        if bundle: st.success(f"稼働AI: {bundle['metrics']['モデル名']}")
        st.divider()
        if st.button("📅 本日・明日の予定＆4社予想を更新", use_container_width=True):
            with st.spinner("4社データを一括更新中..."):
                collect_upcoming_races(100)
                fetch_external_predictions_for_date(datetime.now(JST).strftime("%Y-%m-%d"))
                fetch_external_predictions_for_date((datetime.now(JST) + timedelta(days=1)).strftime("%Y-%m-%d"))
                st.cache_data.clear()
            st.rerun()
        add_days = st.number_input("取得する過去日数（日分）", 1, 365, 7, 1)
        if st.button("📥 過去日数分の結果・払戻を取得", use_container_width=True):
            with st.spinner("高速並列収集を実行中..."): collect_past_days(int(add_days)); st.cache_data.clear()
            st.rerun()
        if st.button("🧠 AIモデルを再学習・精度更新", use_container_width=True):
            with st.spinner("再学習中..."): train_and_validate(); st.cache_data.clear()
            st.rerun()

    if df.empty or bundle is None:
        st.warning("左上の「>」メニューからデータ収集と学習を実行してください。")
        return

    t_today, t_multi, t1, t2 = st.tabs(["🔥 本日のレース", "📋 過去・日程別一覧", "🎯 1レース詳細", "💰 回収率＆精度"])

    def render_race_list_section(target_date, key_prefix):
        mc1, mc2 = st.columns(2)
        velos = sorted(df[df["race_date"] == target_date]["velodrome_name"].unique())
        msv = mc1.selectbox("競輪場", ["全競輪場まとめて表示"] + velos, key=f"{key_prefix}_velo")
        flt = mc2.selectbox("🔍 絞り込み", ["📋 本日の全レース（発走前＋発走済み）", "🚴 発走前（これから始まるレース）", "🏁 発走済み（結果確定レース）", "🔥 3社以上本命一致", "⭐ OP自信度★★★", "🎯 当AI本命確率40%以上"], key=f"{key_prefix}_flt")

        sub_df = df[df["race_date"] == target_date].copy()
        if msv != "全競輪場まとめて表示": sub_df = sub_df[sub_df["velodrome_name"] == msv]

        rows, cards = [], []
        for (vn, rn, rid), grp in sub_df.groupby(["velodrome_name", "race_number", "race_id"]):
            g = grp.copy().sort_values("car_number")
            for k, col in [("印", "kd_mark"), ("OP印", "op_mark"), ("OP星", "op_star"), ("CH印", "ch_mark")]:
                g[col] = g["remark"].apply(lambda x: get_tag(x, k))
            pw = bundle["model_win"].predict_proba(g[bundle["feature_cols"]])[:, 1]
            g["pred_win_prob"] = pw / pw.sum()
            rk = g.sort_values("pred_win_prob", ascending=False).reset_index(drop=True)
            p1, p2, p3 = rk.iloc[0], rk.iloc[1], rk.iloc[2]
            c2_s = "=".join(map(str, sorted([int(p1["car_number"]), int(p2["car_number"])])))
            c3_s = "=".join(map(str, sorted([int(p1["car_number"]), int(p2["car_number"]), int(p3["car_number"])])))
            df_p, o3, o2 = load_payouts_and_odds(rid)
            o2_t = f"{o2[c2_s]:.1f}倍" if (c2_s in o2 and o2[c2_s]<9000) else "オッズ未確定"
            o3_t = f"{o3[c3_s]:.1f}倍" if (c3_s in o3 and o3[c3_s]<9000) else "オッズ未確定"

            kd_c = int(rk[rk["kd_mark"]=="◎"].iloc[0]["car_number"]) if not rk[rk["kd_mark"]=="◎"].empty else "-"
            op_c = int(rk[rk["op_mark"]=="◎"].iloc[0]["car_number"]) if not rk[rk["op_mark"]=="◎"].empty else "-"
            ch_c = int(rk[rk["ch_mark"]=="◎"].iloc[0]["car_number"]) if not rk[rk["ch_mark"]=="◎"].empty else "-"
            star = g["op_star"].iloc[0]
            ai_c = int(p1["car_number"])
            ai_prob = p1["pred_win_prob"] * 100
            agree = sum(1 for c in [kd_c, op_c, ch_c] if c == ai_c)
            judge = f"🔥{agree+1}社一致" if agree >= 2 else ("◎一部一致" if agree == 1 else "⚡評価割れ")

            gs = g.sort_values("finish_rank")
            a1, a2, a3 = gs[gs["finish_rank"]==1], gs[gs["finish_rank"]==2], gs[gs["finish_rank"]==3]
            is_comp = not a1.empty
            if flt == "🚴 発走前（これから始まるレース）" and is_comp: continue
            if flt == "🏁 発走済み（結果確定レース）" and not is_comp: continue
            if flt == "🔥 3社以上本命一致" and agree < 2: continue
            if flt == "⭐ OP自信度★★★" and "★★★" not in star: continue
            if flt == "🎯 当AI本命確率40%以上" and ai_prob < 40.0: continue

            res_123 = "未確定" if not is_comp else f"{int(a1.iloc[0]['car_number'])}-{int(a2.iloc[0]['car_number']) if not a2.empty else '-'}-{int(a3.iloc[0]['car_number']) if not a3.empty else '-'}"
            p2_r, p3_r = df_p[df_p["賭け式"] == "2車複"], df_p[df_p["賭け式"] == "3連複"]
            pay2 = f"{p2_r.iloc[0]['組み合わせ']} ({p2_r.iloc[0]['払戻金_円']:,}円)" if not p2_r.empty else "-"
            pay3 = f"{p3_r.iloc[0]['組み合わせ']} ({p3_r.iloc[0]['払戻金_円']:,}円)" if not p3_r.empty else "-"

            l_raw = g["line_formation_pred"].iloc[0] if "line_formation_pred" in g.columns else ""
            c_regs = get_car_regions(rid)
            l_h, _ = build_rich_line_display(l_raw, g, c_regs, as_html=True)
            l_t, _ = build_rich_line_display(l_raw, g, c_regs, as_html=False)

            cards.append({"velo": vn, "rnum": rn, "n_cars": len(g), "line_html": l_h, "grade": g["race_grade"].iloc[0], "is_comp": is_comp, "res_123": res_123, "ai_c": ai_c, "ai_name": p1["rider_name"], "ai_prob": ai_prob, "judge": judge, "star": star if star!="-" else "", "kd_c": kd_c, "op_c": op_c, "ch_c": ch_c, "c2_s": c2_s, "c3_s": c3_s, "o2_txt": o2_t, "o3_txt": o3_t, "pay2": pay2, "pay3": pay3})
            rows.append({"競輪場": vn, "R": f"{rn}R", "車立て": f"{len(g)}車", "確定並び(地域連携)": l_t, "OP星": star, "当AI本命": f"{CAR_BADGE.get(ai_c,'')} {p1['rider_name']} ({ai_prob:.0f}%)", "Kドリ": CAR_BADGE.get(kd_c, "-") if kd_c!="-" else "-", "OP_AI": CAR_BADGE.get(op_c, "-") if op_c!="-" else "-", "チャリ": CAR_BADGE.get(ch_c, "-") if ch_c!="-" else "-", "判定": judge, "2車複": f"{c2_s} ({o2_t})", "3連複": f"{c3_s} ({o3_t})", "着順": res_123, "2車複払戻": pay2, "3連複払戻": pay3, "_ai": str(ai_c)})

        # 🏁 終了済み（着順確定）を最上部に表示し、その中で競輪場・レース番号順に並べる
        cards.sort(key=lambda x: (0 if x["is_comp"] else 1, x["velo"], int(x["rnum"])))
        rows.sort(key=lambda x: (0 if x["着順"] != "未確定" else 1, x["競輪場"], int(str(x["R"]).replace("R", ""))))

        df_r = pd.DataFrame(rows)
        if not df_r.empty:
            cr = df_r[df_r["着順"] != "未確定"]
            tc = len(cr)
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("📊 本日進行状況", f"🏁終了{tc}R / 🚴発走前{len(df_r)-tc}R")
            if tc > 0:
                h1 = sum(1 for _, r in cr.iterrows() if str(r["着順"]).split("-")[0] == r["_ai"])
                h2 = sum(1 for _, r in cr.iterrows() if r["2車複"].split(" ")[0] == r["2車複払戻"].split(" ")[0] and r["2車複払戻"] != "-")
                h3 = sum(1 for _, r in cr.iterrows() if r["3連複"].split(" ")[0] == r["3連複払戻"].split(" ")[0] and r["3連複払戻"] != "-")
                k2.metric("🥇 1着的中", f"{h1/tc*100:.1f}%", f"{h1}/{tc}R")
                k3.metric("🥈 2車複的中", f"{h2/tc*100:.1f}%", f"{h2}/{tc}R")
                k4.metric("🏆 3連複的中", f"{h3/tc*100:.1f}%", f"{h3}/{tc}R")
            if "スマホ" in view_mode:
                for ci in cards: render_mobile_race_card(ci)
            else:
                st.dataframe(df_r.drop(columns=["_ai"]), use_container_width=True, hide_index=True, height=900)
        else:
            st.info("該当レースがありません（左上の管理メニューから「本日・明日の予定＆4社予想を更新」を押してください）。")

    with t_today:
        today_s = datetime.now(JST).strftime("%Y-%m-%d")
        st.subheader(f"🔥 本日（{today_s}）の開催レース一覧")
        render_race_list_section(today_s, "td")

    with t_multi:
        all_dates = sorted(df["race_date"].unique(), reverse=True)
        msd = st.selectbox("開催日を選択", all_dates, key="m_date")
        render_race_list_section(msd, "ml")

    with t1:
        c1, c2, c3 = st.columns(3)
        t1_dates = sorted(df["race_date"].unique(), reverse=True)
        t1_today = datetime.now(JST).strftime("%Y-%m-%d")
        t1_idx = t1_dates.index(t1_today) if t1_today in t1_dates else 0
        sd = c1.selectbox("開催日", t1_dates, index=t1_idx, key="s_date")
        sv = c2.selectbox("競輪場", sorted(df[df["race_date"] == sd]["velodrome_name"].unique()), key="s_velo")
        sub_sv = df[(df["race_date"] == sd) & (df["velodrome_name"] == sv)]
        r_status_map = {}
        for rn_k, g_k in sub_sv.groupby("race_number"):
            a1_k = g_k[g_k["finish_rank"]==1]
            if not a1_k.empty:
                gs_k = g_k.sort_values("finish_rank")
                r_str_k = "-".join(str(int(x)) for x in gs_k["car_number"].iloc[:3])
                r_status_map[rn_k] = f"{rn_k}R 【🏁終了済み・結果:{r_str_k}】"
            else:
                r_status_map[rn_k] = f"{rn_k}R 【🚴発走前・未確定】"
        sr = c3.selectbox("レース番号（状態）", sorted(r_status_map.keys()), format_func=lambda x: r_status_map[x], key="s_rnum")

        rdf = df[(df["race_date"] == sd) & (df["velodrome_name"] == sv) & (df["race_number"] == sr)].copy().sort_values("car_number")
        for k, col in [("印", "kd_mark"), ("OP印", "op_mark"), ("OP穴", "op_ana"), ("CH印", "ch_mark")]:
            rdf[col] = rdf["remark"].apply(lambda x: get_tag(x, k))
        pw = bundle["model_win"].predict_proba(rdf[bundle["feature_cols"]])[:, 1]
        rdf["pred_win_prob"] = pw / pw.sum()

        df_pay, o3, o2 = load_payouts_and_odds(rdf["race_id"].iloc[0])
        sim_df, df_3f, df_2f, scen_df, df_pat = run_mc_and_3patterns(rdf, o3, o2)
        rs_t1 = rdf.sort_values("finish_rank")
        r1_t1, r2_t1, r3_t1 = rs_t1[rs_t1["finish_rank"]==1], rs_t1[rs_t1["finish_rank"]==2], rs_t1[rs_t1["finish_rank"]==3]
        if not r1_t1.empty:
            c1_s = f"{CAR_BADGE.get(int(r1_t1.iloc[0]['car_number']),'')} {r1_t1.iloc[0]['rider_name']}({r1_t1.iloc[0]['winning_trick'] or '-'})"
            c2_s = f"{CAR_BADGE.get(int(r2_t1.iloc[0]['car_number']),'')} {r2_t1.iloc[0]['rider_name']}" if not r2_t1.empty else "-"
            c3_s = f"{CAR_BADGE.get(int(r3_t1.iloc[0]['car_number']),'')} {r3_t1.iloc[0]['rider_name']}" if not r3_t1.empty else "-"
            p2_t1, p3_t1 = df_pay[df_pay["賭け式"]=="2車複"], df_pay[df_pay["賭け式"]=="3連複"]
            pay_s = f"2車複: {p2_t1.iloc[0]['組み合わせ']}({p2_t1.iloc[0]['払戻金_円']:,}円)" if not p2_t1.empty else "払戻未取得"
            pay_s += f" ／ 3連複: {p3_t1.iloc[0]['組み合わせ']}({p3_t1.iloc[0]['払戻金_円']:,}円)" if not p3_t1.empty else ""
            st.success(f"🏁 **【実際の結果：確定済み】** 🥇1着: **{c1_s}** ｜ 🥈2着: **{c2_s}** ｜ 🥉3着: **{c3_s}** 　💰 **{pay_s}**")
        else:
            st.warning("⏳ **【実際の結果：未確定】** 🥇1着: 未確定 ｜ 🥈2着: 未確定 ｜ 🥉3着: 未確定 　💰 確定払戻: 未確定")
        n_cars = len(rdf)
        shada_txt = f"{n_cars}車立て（{'重賞・波乱傾向' if n_cars>=9 else '標準・ライン重視'}）"
        l_str = rdf["line_formation_pred"].iloc[0] if "line_formation_pred" in rdf.columns else ""
        st.markdown(f'<div style="background:#F0F4F8;color:#111827;padding:10px 14px;border-radius:10px;margin-bottom:10px;border-left:5px solid #1E88E5;"><b>🏟️ レース構成:</b> {shada_txt} &nbsp;｜&nbsp; <b>🔗 確定並び（ライン隊列）:</b> {build_rich_line_display(l_str, rdf, get_car_regions(rdf['race_id'].iloc[0]), as_html=True)[0]}</div>', unsafe_allow_html=True)
        st.markdown("#### 🎯 AI厳選 3パターン予想（本命・展開・大穴）")
        st.dataframe(df_pat, use_container_width=True, hide_index=True)

        c_regs_d = get_car_regions(rdf["race_id"].iloc[0])
        m = rdf.merge(sim_df, left_on=["car_number", "rider_name"], right_on=["車番", "選手名"]).sort_values("pred_win_prob", ascending=False).reset_index(drop=True)
        _, role_map_d = build_rich_line_display(l_str, rdf, c_regs_d, as_html=False)
        disp = pd.DataFrame({
            "人気": [f"{i+1}番" for i in range(len(m))], "車番": [CAR_BADGE.get(int(c), str(c)) for c in m["car_number"]], "選手名": m["rider_name"],
            "出身(地区)": [f"{c_regs_d.get(int(c),('',''))[0]}({c_regs_d.get(int(c),('',''))[1]})" if c_regs_d.get(int(c),('',''))[0] else "-" for c in m["car_number"]],
            "ライン連携・役割": [role_map_d.get(int(c), "-") for c in m["car_number"]],
            "Kドリ": m["kd_mark"], "OP的": m["op_mark"], "OP穴": m["op_ana"], "チャリ": m["ch_mark"],
            "1着率(%)": np.round(m["pred_win_prob"]*100, 1), "3着内(%)": m["3着以内率(%)"],
            "着順": ["未確定" if pd.isna(r) else f"{int(r)}着" for r in m["finish_rank"]]
        })
        st.dataframe(disp, use_container_width=True, hide_index=True, column_config={
            "1着率(%)": st.column_config.ProgressColumn("1着率(%)", format="%.1f%%", min_value=0, max_value=100),
            "3着内(%)": st.column_config.ProgressColumn("3着内(%)", format="%.1f%%", min_value=0, max_value=100),
        })
        ca, cb, cc = st.columns(3)
        ca.markdown("#### 🏆 3連複 上位8点"); ca.dataframe(df_3f, use_container_width=True, hide_index=True)
        cb.markdown("#### 🥈 2車複 上位8点"); cb.dataframe(df_2f, use_container_width=True, hide_index=True)
        cc.markdown("#### 🎲 展開＆確定払戻"); cc.dataframe(scen_df, use_container_width=True, hide_index=True)
        if not df_pay.empty: cc.dataframe(df_pay, use_container_width=True, hide_index=True)

    with t2:
        st.subheader("💰 確定払戻金データに基づく回収率（ROI）バックテスト")
        roi_df = run_roi_backtest(df[df["finish_rank"].notna()].copy(), bundle)
        if not roi_df.empty: st.dataframe(roi_df, use_container_width=True, hide_index=True)
        st.divider()
        st.subheader("📈 モデル精度指標（時間軸分割テスト）")
        st.json(bundle["metrics"])

if __name__ == "__main__":
    main()
