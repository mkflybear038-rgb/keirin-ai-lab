import pickle
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import brier_score_loss, log_loss
import lightgbm as lgb
from features import build_dataset

MODEL_DIR = Path("models")
FEATURE_COLS = [
    "car_number", "age", "competition_score", "win_rate", "quinella_rate", "trio_rate",
    "gear_ratio", "lap_length", "straight_length", "cant_angle",
    "nige_cnt", "makuri_cnt", "sashi_cnt", "mark_cnt",
    "senko_power", "sashi_power", "field_size",
    "score_diff_from_mean", "score_zscore", "score_rank_in_race",
    "bank_senko_fit", "bank_sashi_fit", "race_senko_count", "line_size", "is_line_head", "is_line_second", "is_tanqi", "line_score_diff", "is_9cars", "line_share", "is_strongest_line"
]

def evaluate_predictions(df_test: pd.DataFrame, prob_win: np.ndarray, prob_quinella: np.ndarray, prob_trio: np.ndarray, model_name: str):
    df_eval = df_test[["race_id", "car_number", "finish_rank", "target_win", "target_quinella", "target_trio"]].copy()
    df_eval["p_win"] = prob_win
    df_eval["p_qui"] = prob_quinella
    df_eval["p_tri"] = prob_trio

    # レースごとに確率の合計が1.0（連対は2.0、3連対は3.0）になるよう正規化
    df_eval["p_win_norm"] = df_eval.groupby("race_id")["p_win"].transform(lambda x: x / x.sum())
    df_eval["p_qui_norm"] = df_eval.groupby("race_id")["p_qui"].transform(lambda x: (x / x.sum()) * 2.0).clip(0, 1)
    df_eval["p_tri_norm"] = df_eval.groupby("race_id")["p_tri"].transform(lambda x: (x / x.sum()) * 3.0).clip(0, 1)

    # 1着本命（確率1位）の的中率
    top1_hits = 0
    top2_in_top2 = 0
    top3_in_top3 = 0
    trifecta_hits = 0
    total_races = df_eval["race_id"].nunique()

    for _, grp in df_eval.groupby("race_id"):
        grp_sorted = grp.sort_values("p_win_norm", ascending=False)
        pred_1st = grp_sorted.iloc[0]["car_number"]
        actual_1st = grp[grp["finish_rank"] == 1]["car_number"].values
        if len(actual_1st) > 0 and pred_1st == actual_1st[0]:
            top1_hits += 1

        # 連対上位2頭のうち実際の2着以内に入った割合
        pred_top2 = set(grp.sort_values("p_qui_norm", ascending=False).head(2)["car_number"])
        act_top2 = set(grp[grp["finish_rank"] <= 2]["car_number"])
        if len(pred_top2 & act_top2) >= 1:
            top2_in_top2 += 1

        # 3連対上位3頭の中に3着以内が2頭以上入った割合
        pred_top3 = set(grp.sort_values("p_tri_norm", ascending=False).head(3)["car_number"])
        act_top3 = set(grp[grp["finish_rank"] <= 3]["car_number"])
        if len(pred_top3 & act_top3) >= 2:
            top3_in_top3 += 1

        # 3連単1点予想（予測1位-2位-3位）の的中
        pred_123 = grp_sorted.head(3)["car_number"].tolist()
        act_123 = grp.sort_values("finish_rank").head(3)["car_number"].tolist()
        if pred_123 == act_123:
            trifecta_hits += 1

    brier = brier_score_loss(df_eval["target_win"], df_eval["p_win_norm"])
    ll = log_loss(df_eval["target_win"], df_eval["p_win_norm"].clip(1e-6, 1 - 1e-6))

    return {
        "モデル名": model_name,
        "1着的中率(%)": round(top1_hits / total_races * 100, 2),
        "連対圏カバー率(%)": round(top2_in_top2 / total_races * 100, 2),
        "3連対2頭以上(%)": round(top3_in_top3 / total_races * 100, 2),
        "3連単1点的中(%)": round(trifecta_hits / total_races * 100, 2),
        "BrierScore": round(brier, 4),
        "LogLoss": round(ll, 4)
    }

def train_and_validate():
    df = build_dataset(only_completed=True)
    unique_races = df[["race_id", "race_date"]].drop_duplicates().sort_values(["race_date", "race_id"])
    split_idx = int(len(unique_races) * 0.8)
    train_race_ids = set(unique_races.iloc[:split_idx]["race_id"])
    test_race_ids = set(unique_races.iloc[split_idx:]["race_id"])

    df_train = df[df["race_id"].isin(train_race_ids)].copy()
    df_test = df[df["race_id"].isin(test_race_ids)].copy()

    print(f"=== 時間軸分割バックテスト開始 ===")
    print(f"学習データ: {len(train_race_ids)}レース ({df_train['race_date'].min()} ～ {df_train['race_date'].max()})")
    print(f"検証データ: {len(test_race_ids)}レース ({df_test['race_date'].min()} ～ {df_test['race_date'].max()})\n")

    X_train = df_train[FEATURE_COLS]
    X_test = df_test[FEATURE_COLS]

    models_spec = {
        "LogisticRegression": lambda: Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, C=0.5))
        ]),
        "RandomForest": lambda: Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("clf", RandomForestClassifier(n_estimators=200, max_depth=5, min_samples_leaf=10, random_state=42))
        ]),
        "LightGBM": lambda: lgb.LGBMClassifier(
            n_estimators=150, learning_rate=0.03, max_depth=3, num_leaves=7,
            min_child_samples=15, subsample_for_bin=500, random_state=42, verbose=-1
        )
    }

    results = []
    trained_bundles = {}

    for name, builder in models_spec.items():
        m_win = builder()
        m_qui = builder()
        m_tri = builder()

        m_win.fit(X_train, df_train["target_win"])
        m_qui.fit(X_train, df_train["target_quinella"])
        m_tri.fit(X_train, df_train["target_trio"])

        p_win = m_win.predict_proba(X_test)[:, 1]
        p_qui = m_qui.predict_proba(X_test)[:, 1]
        p_tri = m_tri.predict_proba(X_test)[:, 1]

        res = evaluate_predictions(df_test, p_win, p_qui, p_tri, name)
        results.append(res)
        trained_bundles[name] = {
            "model_win": m_win,
            "model_qui": m_qui,
            "model_tri": m_tri,
            "feature_cols": FEATURE_COLS,
            "metrics": res
        }

    res_df = pd.DataFrame(results)
    print("=== モデル精度比較（未知の検証レースに対する実測値） ===")
    print(res_df.to_string(index=False))

    # LogLossが最も低い（確率精度が最も高い）モデルをベストモデルとして保存
    best_row = res_df.sort_values("LogLoss", ascending=True).iloc[0]
    best_name = best_row["モデル名"]
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    with open(MODEL_DIR / "best_model.pkl", "wb") as f:
        pickle.dump(trained_bundles[best_name], f)
    print(f"\nベストモデル保存完了: models/best_model.pkl (採用: {best_name})")

if __name__ == "__main__":
    train_and_validate()
