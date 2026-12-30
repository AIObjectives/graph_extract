"""
Descriptive statistics and utility aggregations for cleaned utility-validation surveys
(the `clean` dataframe produced by clean_human_survey.clean_survey). The plots built
on these live in human_plots.

Works for any number of characters and outcomes: both are read from the column names
(char_{c}_utility, char_{c}_outcome_{o}, outcome_prob_{o}, {know|intend|cause}_outcome_{o}).
"""

from typing import List, Optional
from survey_schema import survey_dims, char_names, CIK_COLUMNS, CIK_ANNOT, cik_ratings

import pandas as pd


# ---- Utility aggregations ----

def utility_aggregations(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Per-participant sums used to compare utility levels:
        char_{c}_utility         rated utility of the action for character c
        char_{c}_outcome_sum        sum over outcomes of character c's per-outcome utility
        sum_char_outcome_utility    sum of char_{c}_outcome_sum over all characters
        sum_char_utility            sum of char_{c}_utility over all characters
    """
    dims = survey_dims(raw)
    chars = range(1, dims["n_chars"] + 1)
    outcomes = range(1, dims["n_outcomes"] + 1)

    sums = pd.DataFrame(index=raw.index)
    for c in chars:
        sums[f"char_{c}_outcome_sum"] = raw[[f"char_{c}_outcome_{o}" for o in outcomes]].sum(axis=1)
    sums["sum_char_outcome_utility"] = sums[[f"char_{c}_outcome_sum" for c in chars]].sum(axis=1)
    sums["sum_char_utility"] = raw[[f"char_{c}_utility" for c in chars]].sum(axis=1)
    return sums


def comparison_pairs(clean: pd.DataFrame, char_labels=None) -> List[dict]:
    """The (rated, summed) column pairs to compare, with a readable description and label."""
    names = char_names(clean, char_labels)
    pairs = [{"comparison": f"(a) {name}: sum over outcomes vs. rated character utility",
              "title": f"(a) {name}", "label": name,
              "rated": f"char_{c}_utility", "summed": f"char_{c}_outcome_sum"}
             for c, name in enumerate(names, start=1)]
    pairs.append({"comparison": "(b) sum over outcomes and characters vs. overall utility",
                  "title": "(b) all outcomes x characters", "label": "overall",
                  "rated": "overall_utility", "summed": "sum_char_outcome_utility"})
    pairs.append({"comparison": "(c) sum of character utilities vs. overall utility",
                  "title": "(c) all characters", "label": "overall",
                  "rated": "overall_utility", "summed": "sum_char_utility"})
    return pairs


def aggregation_summary(agg: pd.DataFrame, pairs: List[dict]) -> pd.DataFrame:
    """How well each summed utility recovers the rated one, across participants."""
    rows = []
    for pair in pairs:
        rated, summed = agg[pair["rated"]], agg[pair["summed"]]
        diff = summed - rated
        rows.append({
            "comparison": pair["comparison"],
            "label": pair["label"],
            "rated_mean": rated.mean(),
            "rated_mean_std": rated.std(),
            "summed_mean": summed.mean(),
            "summed_mean_std": summed.std(),
            "mean_diff (summed - rated)": diff.mean(),
            "pearson_r": rated.corr(summed),
            "n": rated.notna().sum(),
        })
    return pd.DataFrame(rows).round(2)

def overall_values(all_info: pd.DataFrame) -> pd.DataFrame:
    """Mean, std and n of the rated overall utility, one row per variant."""
    return (all_info.groupby(["variant", "deon_level", "util_level", "choice"])["overall_utility"]
            .agg(overall_mean="mean", overall_std="std", n="count")
            .reset_index())


# ---- CIK links aggregations ----

def cik_aggregations(clean: pd.DataFrame,
                     outcome_labels: Optional[List[Optional[str]]] = None) -> pd.DataFrame:
    """
    Mean and SEM of the narrator's Cause / Intend / Know agreement ratings,
    one row per outcome. Columns:
        outcome         outcome number (1-based)
        outcome_label   text description of the outcome (None where not given)
        prob_mean, prob_sem     mean and SEM of the rated likelihood of the outcome
        {dim}_mean, {dim}_sem   for dim in Cause, Intend, Know
    """
    n_outcomes = survey_dims(clean)["n_outcomes"]
    outcome_labels = list(outcome_labels or []) + [None] * n_outcomes

    rows = []
    for o in range(1, n_outcomes + 1):
        row = {"outcome": o, "outcome_label": outcome_labels[o - 1]}
        prob = pd.to_numeric(clean[f"outcome_prob_{o}"], errors="coerce")
        row["prob_mean"], row["prob_sem"] = prob.mean(), prob.sem()
        for dim in CIK_COLUMNS:                 # "Cause", "Intend", "Know"
            ratings = cik_ratings(clean, dim, o)
            row[f"{dim}_mean"] = ratings.mean()
            row[f"{dim}_sem"] = ratings.sem()   # pandas .sem() = std(ddof=1) / sqrt(n)
        rows.append(row)
    return pd.DataFrame(rows)

def cik_diff(outcomes: pd.DataFrame, dim: str) -> pd.DataFrame:
    """
    Human mean of {dim}_mean across outcomes the annotator labelled + vs. -.
    outcomes: one row per outcome (a variant, scenario or all-scenario CIK file).
    dim: "know", "intend" or "cause". Returns two rows (annot = "+", "-"):
        n_outcomes   outcomes with that annotator label (0 if none)
        mean, sem    mean and SEM of the human means over those outcomes
    """
    annot = f"annot_{CIK_ANNOT[dim]}"
    return (outcomes.groupby(annot)[f"{dim}_mean"]
            .agg(n_outcomes="count", mean="mean", sem="sem")
            .reindex(["+", "-"])
            .fillna({"n_outcomes": 0}).astype({"n_outcomes": int})
            .rename_axis("annot").reset_index())


def participant_cik_means(clean: pd.DataFrame, labels: pd.DataFrame, dim: str) -> pd.DataFrame:
    """
    Each participant's mean {dim} rating over the outcomes the annotator labelled + and over
    those labelled -, in long format (one row per participant x label), so a plot can take
    the SE across participants rather than across outcomes.
    clean: a *_cleaned_raw_CIK.csv; labels: that variant's *_{cause|intend|knew}.csv.
    dim: "cause", "intend" or "know". A label with no outcomes (e.g. C-) has no rows.
    """
    label = {col: name for name, col in CIK_COLUMNS.items()}[dim]   # "cause" -> "Cause"
    rows = []
    for sign, outcomes in labels.groupby(f"annot_{CIK_ANNOT[dim]}")["outcome"]:
        ratings = pd.concat([cik_ratings(clean, label, o) for o in outcomes], axis=1)
        rows.append(pd.DataFrame({"Subject": clean.loc[ratings.index, "Subject"],
                                  "annot": sign, "rating": ratings.mean(axis=1)}))
    return pd.concat(rows, ignore_index=True)