import sqlite3
from pathlib import Path

DB_PATH = Path("data/keirin_ai_lab.db")

def init_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 外部キー制約を有効化（データの整合性を保つため）
    cursor.execute("PRAGMA foreign_keys = ON;")

    # 1. 競輪場マスタテーブル
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS velodromes (
        velodrome_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        lap_length INTEGER,
        straight_length REAL,
        cant_angle REAL,
        bank_features TEXT,
        updated_at TEXT NOT NULL
    );
    """)

    # 2. レース情報テーブル（開催日・競輪場・レース番号の重複を防止）
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS races (
        race_id INTEGER PRIMARY KEY AUTOINCREMENT,
        race_date TEXT NOT NULL,
        velodrome_name TEXT NOT NULL,
        race_number INTEGER NOT NULL CHECK(race_number BETWEEN 1 AND 12),
        race_grade TEXT,
        distance INTEGER,
        weather TEXT,
        wind_direction TEXT,
        wind_speed REAL,
        line_formation_pred TEXT,
        is_line_confirmed INTEGER DEFAULT 0,
        source_url TEXT NOT NULL,
        fetched_at TEXT NOT NULL,
        UNIQUE(race_date, velodrome_name, race_number)
    );
    """)

    # 3. 出走選手・結果テーブル（同じレースに同じ車番が重複しないよう制限）
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS entries (
        entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
        race_id INTEGER NOT NULL,
        car_number INTEGER NOT NULL CHECK(car_number BETWEEN 1 AND 9),
        rider_id TEXT,
        rider_name TEXT NOT NULL,
        rider_class TEXT,
        age INTEGER,
        competition_score REAL,
        win_rate REAL,
        quinella_rate REAL,
        trio_rate REAL,
        gear_ratio REAL,
        line_group INTEGER,
        line_position INTEGER,
        finish_rank INTEGER,
        winning_trick TEXT,
        remark TEXT,
        FOREIGN KEY (race_id) REFERENCES races(race_id) ON DELETE CASCADE,
        UNIQUE(race_id, car_number)
    );
    """)

    # 4. 払戻金テーブル
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS payouts (
        payout_id INTEGER PRIMARY KEY AUTOINCREMENT,
        race_id INTEGER NOT NULL,
        bet_type TEXT NOT NULL,
        combination TEXT NOT NULL,
        payout_amount INTEGER NOT NULL,
        FOREIGN KEY (race_id) REFERENCES races(race_id) ON DELETE CASCADE,
        UNIQUE(race_id, bet_type, combination)
    );
    """)

    conn.commit()
    conn.close()
    print(f"データベースの初期化が完了しました: {DB_PATH}")

if __name__ == "__main__":
    init_database()
