"""Run the whole project: load, model in SQL, test, score, report."""
import json

import pandas as pd

from src.hypotheses import CALL_CAP, cap_effect, channel_gap_within_month, run_hypotheses
from src.load import ROOT, build_database
from src.model import run_model
from src.report_excel import build_workbook

OUT = ROOT / "outputs"


def main():
    con = build_database()

    print("\nHypotheses")
    tests = run_hypotheses(con)
    for t in tests.itertuples():
        p = "p < 0.001" if t.p_value < 0.001 else f"p = {t.p_value:.3f}"
        print(f"  {t.id} {t.hypothesis}: {t.rate_a:.1%} vs {t.rate_b:.1%} ({t.basis.lower()}, {p})")
    gap = channel_gap_within_month(con)
    print(f"     Channel gap inside the same month: {gap * 100:.1f} points")

    saved, lost = cap_effect(con)
    print(f"\nStopping at {CALL_CAP} calls: {saved:.1%} fewer calls, {1 - lost:.1%} of deposits kept")

    m = run_model(con)
    top40 = m["gains"].deposits_captured[3]
    print(f"\nModel AUC on the most recent 20%: {m['test_auc']:.2f} "
          f"(random split would claim {m['random_split_auc']:.2f})")
    print(f"  Calling the top 40% of clients reaches {top40:.0%} of deposits")
    print("  Earlier walk-forward AUCs:", ", ".join(f"{a:.2f}" for a in m["walk_forward_auc"]))

    # Star schema for Power BI, one flat file for SAS
    bi = OUT / "powerbi"
    bi.mkdir(exist_ok=True)
    for name in ("fact_contact", "dim_month"):
        pd.read_sql(f"SELECT * FROM {name}", con).to_csv(bi / f"{name}.csv", index=False)
    pd.read_sql("SELECT * FROM v_call_attempts", con).to_csv(bi / "call_attempts.csv", index=False)
    m["gains"].to_csv(bi / "model_gains.csv", index=False)
    pd.read_sql("""SELECT f.*, d.policy_rate FROM fact_contact f
                   JOIN dim_month d USING (month_start)""", con).to_csv(OUT / "contacts_for_sas.csv", index=False)

    build_workbook(con, OUT / "campaign_business_case.xlsx")
    (OUT / "results.json").write_text(json.dumps({
        "hypotheses": tests.to_dict("records"),
        "channel_gap_within_month": gap,
        "call_cap": CALL_CAP, "calls_saved": saved, "deposits_lost": lost,
        "model": {k: v for k, v in m.items() if k != "gains"},
        "top_40_percent_captures": float(top40)}, indent=2))
    con.close()
    print(f"\nFiles written to {OUT}")


if __name__ == "__main__":
    main()
