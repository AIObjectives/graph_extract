"""
Survey schema primitives: the shape of the cleaned utility-validation survey
DataFrame and which columns hold which ratings. Shared by aggregation_analysis
and human_plots so neither module has to depend on the other.

Everything here is read from the column names (char_{c}_utility,
char_{c}_outcome_{o}, outcome_prob_{o}, {know|intend|cause}_outcome_{o}), so it works for
any number of characters and outcomes.
"""

import re
from typing import Dict, List, Optional

import pandas as pd

# CIK rating columns are named {type}_outcome_{o}, e.g. know_outcome_1.
CIK_COLUMNS = {"Cause": "cause", "Intend": "intend", "Know": "know"}
# CIK column prefix -> letter in the annotator's b_link value (e.g. "C+I-K+")
CIK_ANNOT = {"cause": "C", "intend": "I", "know": "K"}

def survey_dims(clean: pd.DataFrame) -> Dict[str, int]:
    """Number of characters and outcomes, read from the column names."""
    def count(pattern):
        return sum(bool(re.fullmatch(pattern, col)) for col in clean.columns)
    return {"n_chars": count(r"char_\d+_utility"), "n_outcomes": count(r"char_1_outcome_\d+") or count(r"outcome_prob_\d+")}


def char_names(clean: pd.DataFrame, char_labels: Optional[List[Optional[str]]] = None) -> List[str]:
    """Display name per character; falls back to 'char_c' where no label is given."""
    n_chars = survey_dims(clean)["n_chars"]
    char_labels = list(char_labels or []) + [None] * n_chars
    return [char_labels[c] or f"char_{c+1}" for c in range(n_chars)]


def cik_ratings(clean: pd.DataFrame, label: str, o: int) -> pd.Series:
    """One rating type's 1-7 agreement ratings for outcome o."""
    return pd.to_numeric(clean[f"{CIK_COLUMNS[label]}_outcome_{o}"], errors="coerce").dropna()

def labels_from_columns(clean: pd.DataFrame) -> Dict[str, List[str]]:
    """Read back the character/outcome names stored in the *_label columns."""
    n_chars = sum(bool(re.fullmatch(r"char_\d+_label", col)) for col in clean.columns)
    n_outcomes = sum(bool(re.fullmatch(r"outcome_\d+_label", col)) for col in clean.columns)
    return {"characters": [clean[f"char_{c}_label"].iloc[0] for c in range(1, n_chars + 1)],
            "outcomes": [clean[f"outcome_{o}_label"].iloc[0] for o in range(1, n_outcomes + 1)]}
