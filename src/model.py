"""Propensity model: which clients should be called first?

Rows are in date order, so the model trains on the past and is scored on the
most recent 20%. A random split would let it learn from the future.

The policy rate is not a feature: it is the same for every client in a month,
so it cannot help decide which client to call first.
"""
import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import TimeSeriesSplit, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

CATEGORICAL = ["job", "marital", "education", "housing", "loan", "channel",
               "day_of_week", "previous_outcome"]
NUMERIC = ["age", "previous_contacts"]
FEATURES = CATEGORICAL + NUMERIC


def make_model():
    prep = make_column_transformer(
        (OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
        (StandardScaler(), NUMERIC),
    )
    return make_pipeline(prep, LogisticRegression(max_iter=2000))


def fit_and_score(train, test):
    model = make_model().fit(train[FEATURES], train.subscribed)
    return model.predict_proba(test[FEATURES])[:, 1]


def share_captured(y, score, top):
    """Share of all deposits found in the top-scored slice of clients."""
    order = np.argsort(-score, kind="stable")[: int(len(score) * top)]
    return np.asarray(y)[order].sum() / np.sum(y)


def run_model(con):
    df = pd.read_sql("SELECT * FROM fact_contact ORDER BY contact_id", con)
    cut = int(len(df) * 0.8)
    train, test = df[:cut], df[cut:]

    # Headline score: trained on the past, tested on the most recent 20%
    score = fit_and_score(train, test)

    # Stability: walk forward through the earlier months
    walk = []
    for a, b in TimeSeriesSplit(n_splits=4).split(train):
        s = fit_and_score(train.iloc[a], train.iloc[b])
        walk.append(float(roc_auc_score(train.iloc[b].subscribed, s)))

    # Comparison: how good the same model looks on a random split
    r_train, r_test = train_test_split(df, test_size=0.2, stratify=df.subscribed,
                                       random_state=42)
    random_auc = roc_auc_score(r_test.subscribed, fit_and_score(r_train, r_test))

    gains = pd.DataFrame(
        [(t / 10, share_captured(test.subscribed, score, t / 10)) for t in range(1, 11)],
        columns=["clients_called", "deposits_captured"])
    return {"test_auc": float(roc_auc_score(test.subscribed, score)),
            "random_split_auc": float(random_auc),
            "walk_forward_auc": walk,
            "test_from": test.month_start.iloc[0],
            "test_clients": len(test),
            "gains": gains}
