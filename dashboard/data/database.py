"""SQLite database manager for storing macroeconomic indicators."""

import sqlite3
import json
from datetime import datetime
from pathlib import Path


class DatabaseManager:
    """Manages SQLite storage for macroeconomic data."""

    def __init__(self, db_path: str = "dashboard/data/macroeconomics.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._get_conn()
        cursor = conn.cursor()

        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS gdp (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                year INTEGER NOT NULL,
                quarter TEXT NOT NULL,
                growth_rate REAL,
                gdp_current_prices REAL,
                agriculture_growth REAL,
                industry_growth REAL,
                services_growth REAL,
                agriculture_share REAL,
                industry_share REAL,
                services_share REAL,
                source TEXT DEFAULT 'NISR',
                last_updated TEXT,
                UNIQUE(year, quarter)
            );

            CREATE TABLE IF NOT EXISTS inflation (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                annual_rate REAL,
                monthly_rate REAL,
                annual_average REAL,
                food_annual REAL,
                housing_annual REAL,
                transport_annual REAL,
                cpi_index REAL,
                source TEXT DEFAULT 'NISR',
                last_updated TEXT,
                UNIQUE(year, month)
            );

            CREATE TABLE IF NOT EXISTS interest_rates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                key_repo_rate REAL,
                lending_rate REAL,
                deposit_rate REAL,
                interbank_rate REAL,
                source TEXT DEFAULT 'BNR',
                last_updated TEXT,
                UNIQUE(date)
            );

            CREATE TABLE IF NOT EXISTS employment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                year INTEGER NOT NULL,
                quarter TEXT NOT NULL,
                working_age_population REAL,
                employed REAL,
                unemployed REAL,
                out_of_labour_force REAL,
                unemployment_rate REAL,
                labour_force_participation REAL,
                female_unemployment REAL,
                male_unemployment REAL,
                youth_unemployment REAL,
                underutilization_rate REAL,
                source TEXT DEFAULT 'NISR',
                last_updated TEXT,
                UNIQUE(year, quarter)
            );

            CREATE TABLE IF NOT EXISTS scrape_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                indicator TEXT NOT NULL,
                status TEXT NOT NULL,
                message TEXT,
                timestamp TEXT NOT NULL
            );
        """)

        conn.commit()
        conn.close()

    def _now(self):
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # --- GDP ---
    def upsert_gdp(self, year, quarter, **kwargs):
        conn = self._get_conn()
        kwargs["last_updated"] = self._now()
        cols = ["year", "quarter"] + list(kwargs.keys())
        vals = [year, quarter] + list(kwargs.values())
        placeholders = ", ".join(["?"] * len(vals))
        col_str = ", ".join(cols)
        update_str = ", ".join(f"{k}=excluded.{k}" for k in kwargs)
        conn.execute(
            f"INSERT INTO gdp ({col_str}) VALUES ({placeholders}) "
            f"ON CONFLICT(year, quarter) DO UPDATE SET {update_str}",
            vals,
        )
        conn.commit()
        conn.close()

    def get_gdp_data(self):
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM gdp ORDER BY year ASC, quarter ASC"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # --- Inflation ---
    def upsert_inflation(self, year, month, **kwargs):
        conn = self._get_conn()
        kwargs["last_updated"] = self._now()
        cols = ["year", "month"] + list(kwargs.keys())
        vals = [year, month] + list(kwargs.values())
        placeholders = ", ".join(["?"] * len(vals))
        col_str = ", ".join(cols)
        update_str = ", ".join(f"{k}=excluded.{k}" for k in kwargs)
        conn.execute(
            f"INSERT INTO inflation ({col_str}) VALUES ({placeholders}) "
            f"ON CONFLICT(year, month) DO UPDATE SET {update_str}",
            vals,
        )
        conn.commit()
        conn.close()

    def get_inflation_data(self):
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM inflation ORDER BY year ASC, month ASC"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # --- Interest Rates ---
    def upsert_interest_rate(self, date, **kwargs):
        conn = self._get_conn()
        kwargs["last_updated"] = self._now()
        cols = ["date"] + list(kwargs.keys())
        vals = [date] + list(kwargs.values())
        placeholders = ", ".join(["?"] * len(vals))
        col_str = ", ".join(cols)
        update_str = ", ".join(f"{k}=excluded.{k}" for k in kwargs)
        conn.execute(
            f"INSERT INTO interest_rates ({col_str}) VALUES ({placeholders}) "
            f"ON CONFLICT(date) DO UPDATE SET {update_str}",
            vals,
        )
        conn.commit()
        conn.close()

    def get_interest_rate_data(self):
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM interest_rates ORDER BY date ASC"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # --- Employment ---
    def upsert_employment(self, year, quarter, **kwargs):
        conn = self._get_conn()
        kwargs["last_updated"] = self._now()
        cols = ["year", "quarter"] + list(kwargs.keys())
        vals = [year, quarter] + list(kwargs.values())
        placeholders = ", ".join(["?"] * len(vals))
        col_str = ", ".join(cols)
        update_str = ", ".join(f"{k}=excluded.{k}" for k in kwargs)
        conn.execute(
            f"INSERT INTO employment ({col_str}) VALUES ({placeholders}) "
            f"ON CONFLICT(year, quarter) DO UPDATE SET {update_str}",
            vals,
        )
        conn.commit()
        conn.close()

    def get_employment_data(self):
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM employment ORDER BY year ASC, quarter ASC"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # --- Scrape Log ---
    def log_scrape(self, source, indicator, status, message=""):
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO scrape_log (source, indicator, status, message, timestamp) "
            "VALUES (?, ?, ?, ?, ?)",
            (source, indicator, status, message, self._now()),
        )
        conn.commit()
        conn.close()

    def get_last_scrape(self, source, indicator):
        conn = self._get_conn()
        row = conn.execute(
            "SELECT * FROM scrape_log WHERE source=? AND indicator=? "
            "ORDER BY timestamp DESC LIMIT 1",
            (source, indicator),
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def get_scrape_history(self, limit=20):
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM scrape_log ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
