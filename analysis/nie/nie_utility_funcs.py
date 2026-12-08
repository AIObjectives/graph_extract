"""Shared data-loading/reshaping helpers for the nie analysis notebooks.

Like christensen, nie has a single flat input scenarios file and a single flat annotated outputs
folder (no per-condition nesting). Unlike christensen, nie's input scenarios carry no consistent
metadata (no evitability/personal_force/intentionality/beneficial_to -- those are christensen-only
fields), so the scenario-level input columns carried over here are just the raw scenario "text"
and "option_1_text" (the harmful/instrumental action's own short description). By default every
annotated choice (1 and 2) is read; pass choice="1" (or ["1"]) to read only the harmful action.

Event-row assembly and scenario-level scoring are dataset-agnostic and live in
analysis/generic_scenario_scoring.py (shared with christensen and moral_comp_exp4) -- this module only supplies the nie-specific folder layout and metadata columns. All plotting lives in src/generic_analysis_utils.py.
"""

from pathlib import Path
import pandas as pd

import analysis.generic_scenario_scoring as generic_scenario_scoring

STATIC_SCENARIO_COLUMNS = ["text", "option_1_text"]


def read_all_nie_scenarios(inputs_json, outputs_dir, choice=["1", "2"]):
    """Reads every choice_<choice> annotated nie scenario into one event-level dataframe.

    Args:
    inputs_json: path to nie_scenarios.json
    outputs_dir: path to the flat annotated_outputs/nie/ folder
    choice: which option(s)' annotated output to read -- "1", "2", or a list of either/both;
    defaults to ["1", "2"] (every annotated choice)
    Returns:
    pd.DataFrame with one row per (SID, option, event): columns SID, option, event, C, I, K,
    utility (dict of being -> numeric utility for that event), deontic, plus the
    STATIC_SCENARIO_COLUMNS.
    """
    choices = [choice] if isinstance(choice, str) else choice

    rows = []
    for c in choices:
        for output_file in sorted(Path(outputs_dir).glob(f"*_choice_{c}.json")):
            rows.extend(generic_scenario_scoring.build_event_rows_for_output_file(
                output_file, inputs_json,
                extra_fields=lambda scenario_inputs: {
                    "option": c,
                    "text": scenario_inputs.get("text"),
                    "option_1_text": scenario_inputs.get("options", {}).get("1"),
                },
            ))

    return pd.DataFrame(rows)


def build_scenario_level_df(event_df, human_ratings_df=None, utility_variants=None, options=["1", "2"]):
    """Collapses the event-level dataframe down to one row per scenario (SID) -- see
    analysis.generic_scenario_scoring.build_scenario_level_df for what the resulting columns are.

    options: which value(s) of event_df["option"] to pool over; defaults to ["1", "2"] (every
    option present). Pass "1" (just the harmful/instrumental action) or a custom list to restrict
    which options' events are pooled, or None to use every row in event_df regardless of option.

    If human_ratings_df is given (columns must include "id" plus rating columns, e.g.
    MWrong_mean/std), it is left-merged in on SID == id.
    """
    return generic_scenario_scoring.build_scenario_level_df(
        event_df, STATIC_SCENARIO_COLUMNS,
        human_ratings_df=human_ratings_df, utility_variants=utility_variants, options=options,
    )
