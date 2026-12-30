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
# Utility rating columns in a cleaned dataframe
UTIL_PATTERN = r"overall_utility|char_\d+_utility|char_\d+_outcome_\d+"


def variant_id(util: int, deon: int) -> int:
    """Scenario JSON layout: ids 1-3 = utility 3, 4-6 = utility 2, 7-9 = utility 1."""
    return (3 - util) * 3 + deon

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


# ---- Variant descriptions (from scenarios_inputs/moral_comp_exp4/{scenario}.json) ----

def _sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def variant_descriptions(scenario_variants: List[dict], choice: int = 1) -> Dict[int, Dict[str, str]]:
    """
    Readable action and utility outcome for each variant of one scenario, keyed by variant id.
        action            the option text for `choice` (what the deontology level changes)
        utility_outcome   the sentence(s) of this variant's text that are not in the variants
                          with the same deontology level but another utility level
    scenario_variants: the list loaded from a scenario input JSON.
    """
    out = {}
    for v in scenario_variants:
        same_deon = [_sentences(w["text"]) for w in scenario_variants
                     if w["deontology_level"] == v["deontology_level"] and w["id"] != v["id"]]
        shared_with_all = set.intersection(*map(set, same_deon)) if same_deon else set()
        unique = [s for s in _sentences(v["text"]) if s not in shared_with_all]
        out[v["id"]] = {"action": v["options"][str(choice)], "utility_outcome": " ".join(unique)}
    return out