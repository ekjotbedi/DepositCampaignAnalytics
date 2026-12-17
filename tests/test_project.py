import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.hypotheses import cap_effect
from src.load import build_database, clean_contacts, read_contacts, validate


@pytest.fixture(scope="module")
def con():
    c = build_database()
    yield c
    c.close()


def test_no_rows_lost_in_the_sql_model(con):
    expected = len(read_contacts().drop_duplicates())
    assert con.execute("SELECT COUNT(*) FROM fact_contact").fetchone()[0] == expected


def test_call_duration_never_reaches_the_model(con):
    columns = [r[1] for r in con.execute("PRAGMA table_info(fact_contact)")]
    assert "duration" not in columns


def test_every_month_has_the_right_policy_rate(con):
    rates = dict(con.execute("SELECT month_start, policy_rate FROM dim_month"))
    assert rates["2008-05-01"] == 4.00
    assert rates["2008-07-01"] == 4.25   # changed on 9 July
    assert rates["2009-05-01"] == 1.00   # changed on 13 May
    assert None not in rates.values()


def test_call_attempts_add_up_to_total_calls(con):
    total = con.execute("SELECT SUM(calls_made) FROM fact_contact").fetchone()[0]
    placed = con.execute("SELECT SUM(calls_placed) FROM v_call_attempts").fetchone()[0]
    assert placed == total


def test_cap_effect_on_a_small_example():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE fact_contact (calls_made INT, subscribed INT)")
    c.executemany("INSERT INTO fact_contact VALUES (?, ?)", [(1, 1), (2, 0), (8, 1), (9, 0)])
    saved, lost = cap_effect(c, cap=6)
    assert saved == 5 / 20   # 2 calls saved on one client, 3 on the other
    assert lost == 1 / 2


def test_validation_stops_bad_data():
    df = clean_contacts(read_contacts())
    df.loc[0, "age"] = 250
    with pytest.raises(ValueError, match="ages"):
        validate(df)
