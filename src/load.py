"""Collect, validate and clean the source files, then build the SQLite model."""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "outputs" / "campaign.db"
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
          "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}


def read_contacts():
    df = pd.read_csv(ROOT / "data" / "bank_marketing.csv", sep=";")
    df.columns = df.columns.str.replace(".", "_", regex=False)
    return df


def clean_contacts(df):
    """Drop exact duplicates, rebuild the calendar month, remove the leaky column."""
    df = df.drop_duplicates().reset_index(drop=True)

    # The file has no year, but it is sorted by date from May 2008 to Nov 2010.
    # So every time the month number goes down, a new year has started.
    month = df["month"].map(MONTHS)
    year = 2008 + (month.diff() < 0).cumsum()
    df["month_start"] = year.astype(str) + "-" + month.astype(str).str.zfill(2) + "-01"

    # Call duration is only known after the call ends, so it cannot be used to
    # decide who to call. Keeping it would leak the answer into the model.
    df = df.drop(columns=["duration", "month"])
    df.insert(0, "contact_id", range(1, len(df) + 1))
    return df


def validate(df):
    """Stop the run if the data breaks a rule the analysis depends on."""
    checks = {
        "no missing values": df.notna().all().all(),
        "contact_id is unique": df["contact_id"].is_unique,
        "target is yes/no": set(df["y"]) == {"yes", "no"},
        "every client was called at least once": (df["campaign"] >= 1).all(),
        "ages are plausible": df["age"].between(16, 100).all(),
        "dates run May 2008 to Nov 2010": (df["month_start"].min(), df["month_start"].max())
                                          == ("2008-05-01", "2010-11-01"),
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ValueError("Data checks failed: " + ", ".join(failed))
    return list(checks)


def build_database():
    raw = read_contacts()
    df = clean_contacts(raw)
    checks = validate(df)
    rates = pd.read_csv(ROOT / "data" / "ecb_policy_rate.csv")

    DB.parent.mkdir(exist_ok=True)
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    df.to_sql("stg_contact", con, index=False)
    rates.to_sql("stg_policy_rate", con, index=False)
    for script in ("01_build_model.sql", "02_analysis_views.sql"):
        con.executescript((ROOT / "sql" / script).read_text())
    con.commit()
    print(f"Loaded {len(raw):,} rows, removed {len(raw) - len(df)} duplicates, "
          f"passed {len(checks)} data checks")
    return con
