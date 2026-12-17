"""Test the business hypotheses before recommending anything."""
import pandas as pd
from scipy.stats import chi2_contingency

CALL_CAP = 6  # recommended maximum calls per client (see the Excel business case)


def compare(won_a, n_a, won_b, n_b):
    """Chi-square test on two conversion rates."""
    p = chi2_contingency([[won_a, n_a - won_a], [won_b, n_b - won_b]])[1]
    return won_a / n_a, won_b / n_b, p


def run_hypotheses(con):
    rows = []

    # H1: once a client has had six calls, further calls rarely pay off
    calls = pd.read_sql("SELECT * FROM v_call_attempts", con)
    early, late = calls[calls.call_number <= CALL_CAP], calls[calls.call_number > CALL_CAP]
    rows.append(["H1", f"Calls 1-{CALL_CAP} convert better than later calls",
                 *compare(early.deposits.sum(), early.calls_placed.sum(),
                          late.deposits.sum(), late.calls_placed.sum()), "Per call"])

    # H2: clients who bought in an earlier campaign convert better
    seg = pd.read_sql("SELECT * FROM v_segment_performance", con)
    prev = seg[seg.dimension == "Previous campaign"].set_index("segment")
    rows.append(["H2", "Past buyers convert better than clients never contacted before",
                 *compare(prev.deposits["success"], prev.clients["success"],
                          prev.deposits["nonexistent"], prev.clients["nonexistent"]),
                 "Per client"])

    # H3: cellular converts better than landline
    ch = seg[seg.dimension == "Channel"].set_index("segment")
    rows.append(["H3", "Cellular converts better than landline",
                 *compare(ch.deposits["cellular"], ch.clients["cellular"],
                          ch.deposits["telephone"], ch.clients["telephone"]), "Per client"])

    return pd.DataFrame(rows, columns=["id", "hypothesis", "rate_a", "rate_b",
                                       "p_value", "basis"])


def cap_effect(con, cap=CALL_CAP, where="1=1"):
    """Share of calls saved and share of deposits lost if calling stops at `cap`."""
    saved, lost = con.execute(f"""
        SELECT 1.0 * SUM(MAX(calls_made - {int(cap)}, 0)) / SUM(calls_made),
               1.0 * SUM(subscribed * (calls_made > {int(cap)})) / SUM(subscribed)
        FROM fact_contact WHERE {where}""").fetchone()
    return saved, lost


def channel_gap_within_month(con):
    """Cellular minus landline conversion, compared inside each month.

    Landline was used mostly in the weak early months, so the raw gap mixes
    channel with timing. Comparing inside each month removes the timing part.
    Months are weighted by their number of landline clients.
    """
    m = pd.read_sql("SELECT * FROM v_channel_by_month", con).dropna()
    gap = m.cellular_conversion - m.telephone_conversion
    return (gap * m.telephone_clients).sum() / m.telephone_clients.sum()
