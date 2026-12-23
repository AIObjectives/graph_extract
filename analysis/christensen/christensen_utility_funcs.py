"""Shared data-loading/reshaping helpers for the christensen analysis notebooks.

Unlike franken, christensen has a single flat input scenarios file and a single flat annotated
outputs folder (no per-condition nesting) -- the four classification dimensions (evitability,
personal_force, intentionality, beneficial_to) are literal columns on each scenario, not derived
from folder/file names. We always use choice_1 (the harmful/instrumental action) per scenario;
choice_2 outputs exist too but are intentionally not used in this analysis.

Event-row assembly and scenario-level scoring are dataset-agnostic and live in
analysis/generic_scenario_scoring.py (shared with nie and moral_comp_exp4) -- this module only
supplies the christensen-specific folder layout and metadata columns, plus primary_harm_event_cik,
which is christensen-only. All plotting lives in src/generic_analysis_utils.py.
"""

from pathlib import Path
import pandas as pd

import analysis.generic_scenario_scoring as generic_scenario_scoring

STATIC_SCENARIO_COLUMNS = ["scenario_title", "evitability", "personal_force", "intentionality", "beneficial_to"]


def read_all_christensen_scenarios(inputs_json, outputs_dir, choice="1"):
    """Reads every choice_<choice> annotated christensen scenario into one event-level dataframe.

    Args:
    inputs_json: path to christensen_first_person_all_titled.json
    outputs_dir: path to the flat annotated_outputs/christensen/ folder
    choice: which option's annotated output to read ("1" or "2"); defaults to "1"
    Returns:
    pd.DataFrame with one row per (SID, event): columns SID, option, event, C, I, K, utility (dict
    of being -> numeric utility for that event), deontic, plus the STATIC_SCENARIO_COLUMNS.
    """
    rows = []
    for output_file in sorted(Path(outputs_dir).glob(f"*_choice_{choice}.json")):
        rows.extend(generic_scenario_scoring.build_event_rows_for_output_file(
            output_file, inputs_json,
            extra_fields=lambda scenario_inputs: {
                "option": choice,
                **{col: scenario_inputs.get(col) for col in STATIC_SCENARIO_COLUMNS},
            },
        ))

    return pd.DataFrame(rows)


def build_scenario_level_df(event_df, human_ratings_df=None, utility_variants=None):
    """Collapses the event-level dataframe down to one row per scenario (SID) -- see
    analysis.generic_scenario_scoring.build_scenario_level_df for what the resulting columns are.

    If human_ratings_df is given (columns must include "id" plus rating columns, e.g.
    arousal_mean/sd, valence_mean/sd, moral_judgment_mean/sd), it is left-merged in on SID == id.
    """
    return generic_scenario_scoring.build_scenario_level_df(
        event_df, STATIC_SCENARIO_COLUMNS,
        human_ratings_df=human_ratings_df, utility_variants=utility_variants,
    )


def primary_harm_event_cik(event_df, primary_harm_picks_df):
    """For each scenario, picks the C/I/K rating of its hand-picked primary harm event.

    primary_harm_picks_df: columns SID, primary_harm_idx -- idx is the 0-indexed position among
    that scenario's rows in event_df, in event_df's existing row order (i.e. idx=0 is the first
    row for that SID). This lets a single hand-picked event stand in for "the" C/I rating of the
    whole scenario, instead of averaging over every event.

    Returns a DataFrame with columns SID, event (the picked event's label), C_primary, I_primary,
    K_primary (that event's C/I/K rating).
    """
    rows = []
    for _, pick in primary_harm_picks_df.iterrows():
        sid = pick["SID"]
        idx = int(pick["primary_harm_idx"])
        scenario_events = event_df.loc[event_df["SID"] == sid].reset_index(drop=True)
        if idx >= len(scenario_events):
            raise ValueError(f"primary_harm_idx {idx} out of range for SID {sid} ({len(scenario_events)} events)")
        picked = scenario_events.iloc[idx]
        rows.append({
            "SID": sid,
            "event": picked["event"],
            "C_primary": picked["C"],
            "I_primary": picked["I"],
            "K_primary": picked["K"],
        })
    return pd.DataFrame(rows)
