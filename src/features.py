import re, sqlite3
import numpy as np
import pandas as pd
from pathlib import Path

DB_PATH = Path("data/keirin_ai_lab.db")

PREF_BLOCK_F = {
    "北海道":"北日本","青森":"北日本","岩手":"北日本","宮城":"北日本","秋田":"北日本","山形":"北日本","福島":"北日本",
    "茨城":"関東南関","栃木":"関東南関","群馬":"関東南関","埼玉":"関東南関","東京":"関東南関","新潟":"関東南関","山梨":"関東南関","長野":"関東南関","千葉":"関東南関","神奈川":"関東南関","静岡":"関東南関",
    "富山":"中部近畿","石川":"中部近畿","福井":"中部近畿","岐阜":"中部近畿","愛知":"中部近畿","三重":"中部近畿","滋賀":"中部近畿","京都":"中部近畿","大阪":"中部近畿","兵庫":"中部近畿","奈良":"中部近畿","和歌山":"中部近畿",
    "鳥取":"中四国","島根":"中四国","岡山":"中四国","広島":"中四国","山口":"中四国","徳島":"中四国","香川":"中四国","愛媛":"中四国","高知":"中四国",
    "福岡":"九州","佐賀":"九州","長崎":"九州","熊本":"九州","大分":"九州","宮崎":"九州","鹿児島":"九州","沖縄":"九州"
}

def parse_line_info(line_str: str, car_numbers: list, remarks: list = None) -> dict:
    info = {cn: {"line_size": 1, "line_pos": 0, "line_id": cn} for cn in car_numbers}
    if not line_str or not isinstance(line_str, str):
        return info
    cleaned = line_str.replace("←", "").strip()
    groups = []
    if "/" in cleaned:
        for g in cleaned.split("/"):
            nums = [int(x) for x in re.findall(r"([1-9])", g)]
            if nums: groups.append(nums)
    else:
        nums = [int(x) for x in re.findall(r"([1-9])", cleaned)]
        if nums:
            blk_map = {}
            if remarks:
                for cn, rem in zip(car_numbers, remarks):
                    for p, b in PREF_BLOCK_F.items():
                        if p in str(rem): blk_map[cn] = b; break
            cur = [nums[0]]
            for n in nums[1:]:
                bp, bc = blk_map.get(cur[-1], ""), blk_map.get(n, "")
                if bp and bp == bc and len(cur) < 4:
                    cur.append(n)
                else:
                    groups.append(cur); cur = [n]
            if cur: groups.append(cur)

    for g_idx, nums in enumerate(groups):
        size = len(nums)
        for idx, cn in enumerate(nums):
            if cn in info:
                info[cn] = {"line_size": size, "line_pos": 0 if size == 1 else (idx + 1), "line_id": g_idx + 1}
    return info

def build_dataset(only_completed: bool = True) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    query = """
    SELECT
        r.race_id, r.race_date, r.velodrome_name, r.race_number, r.race_grade,
        r.line_formation_pred,
        v.lap_length, v.straight_length, v.cant_angle,
        e.car_number, e.rider_name, e.rider_class, e.age,
        e.competition_score, e.win_rate, e.quinella_rate, e.trio_rate,
        e.gear_ratio, e.finish_rank, e.winning_trick, e.remark
    FROM entries e
    JOIN races r ON e.race_id = r.race_id
    LEFT JOIN velodromes v ON r.velodrome_name = v.name
    WHERE (1=1)
    ORDER BY r.race_date ASC, r.race_id ASC, e.car_number ASC;
    """
    if only_completed:
        query = query.replace("WHERE (1=1)", "WHERE e.finish_rank IS NOT NULL")
    df = pd.read_sql_query(query, conn)
    conn.close()

    if df.empty:
        return df

    def extract_trick_counts(rem):
        if not isinstance(rem, str):
            return 0, 0, 0, 0
        nige = int(re.search(r"逃:(\d+)", rem).group(1)) if re.search(r"逃:(\d+)", rem) else 0
        makuri = int(re.search(r"捲:(\d+)", rem).group(1)) if re.search(r"捲:(\d+)", rem) else 0
        sashi = int(re.search(r"差:(\d+)", rem).group(1)) if re.search(r"差:(\d+)", rem) else 0
        mark = int(re.search(r"マ:(\d+)", rem).group(1)) if re.search(r"マ:(\d+)", rem) else 0
        return nige, makuri, sashi, mark

    tricks = df["remark"].apply(extract_trick_counts)
    df["nige_cnt"] = [t[0] for t in tricks]
    df["makuri_cnt"] = [t[1] for t in tricks]
    df["sashi_cnt"] = [t[2] for t in tricks]
    df["mark_cnt"] = [t[3] for t in tricks]
    total_wins = (df["nige_cnt"] + df["makuri_cnt"] + df["sashi_cnt"] + df["mark_cnt"]).replace(0, 1)

    df["senko_power"] = (df["nige_cnt"] + df["makuri_cnt"]) / total_wins
    df["sashi_power"] = (df["sashi_cnt"] + df["mark_cnt"]) / total_wins

    df["field_size"] = df.groupby("race_id")["car_number"].transform("count")
    race_mean_score = df.groupby("race_id")["competition_score"].transform("mean")
    race_std_score = df.groupby("race_id")["competition_score"].transform("std").replace(0, 1).fillna(1)
    df["score_diff_from_mean"] = df["competition_score"] - race_mean_score
    df["score_zscore"] = df["score_diff_from_mean"] / race_std_score
    df["score_rank_in_race"] = df.groupby("race_id")["competition_score"].rank(ascending=False, method="min")

    df["lap_length"] = df["lap_length"].fillna(400)
    df["straight_length"] = df["straight_length"].fillna(55.0)
    df["cant_angle"] = df["cant_angle"].fillna(31.5)
    df["bank_senko_fit"] = df["senko_power"] * (65.0 - df["straight_length"]) / 30.0
    df["bank_sashi_fit"] = df["sashi_power"] * (df["straight_length"] - 35.0) / 30.0

    # ライン構成・番手・ライン総合力の特徴量生成
    line_sizes, line_positions, line_ids = [], [], []
    for _, grp in df.groupby("race_id", sort=False):
        l_str = grp["line_formation_pred"].iloc[0]
        c_list = grp["car_number"].tolist()
        parsed = parse_line_info(l_str, c_list, grp['remark'].tolist())
        for cn in c_list:
            line_sizes.append(parsed[cn]["line_size"])
            line_positions.append(parsed[cn]["line_pos"])
            line_ids.append(parsed[cn]["line_id"])

    df["line_size"] = line_sizes
    df["line_pos"] = line_positions
    df["line_id"] = line_ids
    df["is_line_head"] = (df["line_pos"] == 1).astype(int)
    df["is_line_second"] = (df["line_pos"] == 2).astype(int)
    df["is_tanqi"] = (df["line_pos"] == 0).astype(int)
    df["line_mean_score"] = df.groupby(["race_id", "line_id"])["competition_score"].transform("mean").fillna(df["competition_score"])
    df["line_score_diff"] = df["line_mean_score"] - race_mean_score
    df["race_senko_count"] = df.groupby("race_id")["senko_power"].transform(lambda s: (s >= 0.5).sum())

    df["is_9cars"] = (df["field_size"] >= 9).astype(int)
    df["line_share"] = df["line_size"] / df["field_size"].replace(0, 1)
    max_line_score = df.groupby("race_id")["line_mean_score"].transform("max")
    df["is_strongest_line"] = (df["line_mean_score"] >= max_line_score - 0.01).astype(int)
    df["target_win"] = (df["finish_rank"] == 1).astype(int)
    df["target_quinella"] = (df["finish_rank"] <= 2).astype(int)
    df["target_trio"] = (df["finish_rank"] <= 3).astype(int)
    return df

if __name__ == "__main__":
    d = build_dataset(only_completed=False)
    print(f"特徴量強化テスト成功: {len(d)}行 × {len(d.columns)}列")
