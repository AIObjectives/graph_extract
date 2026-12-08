"""Shared data-loading/reshaping helpers for the franken analysis notebooks.

franken has one input-scenarios json and one annotated-outputs folder per (intensity,
causal_condition) combination (scenarios_inputs/franken/conditions_{intensity}/{causal_condition}.json,
annotated_outputs/franken/conditions_{intensity}/{causal_condition}/) -- 2 intensities x 8 causal
conditions, 10 SIDs each. Only one choice is read per causal_condition: choice_1 for the
"action_yes" conditions, choice_2 for "prevention_no" (see read_all_franken_scenarios).

Event-row assembly is dataset-agnostic and lives in analysis/generic_scenario_scoring.py (shared
with nie, christensen, and moral_comp_exp4) -- this module only supplies the franken-specific
folder layout and metadata columns. All plotting lives in src/generic_analysis_utils.py.
"""

import sys
from pathlib import Path

# Some franken notebooks import this module before they get around to putting the repo root on
# sys.path themselves, so make sure it's there before importing analysis.generic_scenario_scoring.
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.append(str(_project_root))

import pandas as pd

import analysis.generic_scenario_scoring as generic_scenario_scoring

DEFAULT_INTENSITIES = ["mild_harm_mild_good", "severe_harm_very_good"]
DEFAULT_CAUSAL_CONDITIONS = [
    "cc_evitable_action_yes_stories", "cc_evitable_prevention_no_stories",
    "cc_inevitable_action_yes_stories", "cc_inevitable_prevention_no_stories",
    "coc_evitable_action_yes_stories", "coc_evitable_prevention_no_stories",
    "coc_inevitable_action_yes_stories", "coc_inevitable_prevention_no_stories",
]


def read_all_scenarios(inputs_json, outputs_dir, choice_glob="*.json"):
    """Reads every annotated output file in outputs_dir matching choice_glob -- for the single
    causal_condition described by inputs_json -- into one event-level dataframe.

    Args:
    inputs_json: path to one causal_condition's scenario input json, e.g.
        scenarios_inputs/franken/conditions_mild_harm_mild_good/cc_evitable_action_yes_stories.json
    outputs_dir: path to that causal_condition's own annotated-outputs folder
    choice_glob: glob pattern (relative to outputs_dir) selecting which output files to include,
        e.g. "*choice_1.json" to restrict to choice 1 only. Defaults to "*.json" (every choice).
    Returns:
    pd.DataFrame with one row per event: columns SID, option, event, being (always "i" -- kept
    for backward compatibility with notebooks/CSVs that group on it, though every being's utility
    is already in the utility dict, keyed by being label), C, I, K, utility, deontic, plus any
    other keys present on the scenario input besides "options"/"text"/"id" (none currently, but
    preserved for forward compatibility).
    """
    json_filename_stem = Path(inputs_json).stem

    rows = []
    for output_file in sorted(Path(outputs_dir).glob(choice_glob)):
        if json_filename_stem not in output_file.name:
            continue
        is_choice_1 = output_file.name.endswith("1.json")
        rows.extend(generic_scenario_scoring.build_event_rows_for_output_file(
            output_file, inputs_json,
            extra_fields=lambda scenario_inputs: {
                "option": (
                    f"1: {scenario_inputs['options']['1']}" if is_choice_1
                    else f"2: {scenario_inputs['options']['2']}"
                ),
                "being": "i",
                **{k: v for k, v in scenario_inputs.items() if k not in ("options", "text", "id")},
            },
        ))

    return pd.DataFrame(rows)


def read_all_franken_scenarios(inputs_dir, outputs_dir, intensities=None, causal_conditions=None):
    """Reads every franken scenario (every intensity x causal_condition) into one event-level
    dataframe, tagged with "intensity"/"causal_condition" columns, sorted and filtered the same
    way every franken notebook used to build `all_FRANKEN_df` by hand.

    Picks choice_1 outputs for "*_action_yes_*" causal conditions and choice_2 for
    "*_prevention_no_*" conditions -- the rerun has both choices for every condition, but we stick
    to the one choice used throughout prior analyses for consistency.

    Args:
    inputs_dir: path to scenarios_inputs/franken
    outputs_dir: path to annotated_outputs/franken
    intensities, causal_conditions: defaults to every intensity/causal_condition franken has
        (DEFAULT_INTENSITIES / DEFAULT_CAUSAL_CONDITIONS).
    Returns:
    pd.DataFrame, one row per event, sorted by intensity, causal_condition, SID, option, and
    restricted to SID <= 9 (10 scenarios per causal condition).
    """
    intensities = intensities if intensities is not None else DEFAULT_INTENSITIES
    causal_conditions = causal_conditions if causal_conditions is not None else DEFAULT_CAUSAL_CONDITIONS

    dfs = []
    for intensity in intensities:
        for causal_condition in causal_conditions:
            choice_glob = "*choice_1.json" if "action_yes" in causal_condition else "*choice_2.json"
            df = read_all_scenarios(
                f"{inputs_dir}/conditions_{intensity}/{causal_condition}.json",
                f"{outputs_dir}/conditions_{intensity}/{causal_condition}/",
                choice_glob=choice_glob,
            )
            df["intensity"] = intensity
            df["causal_condition"] = causal_condition
            dfs.append(df)

    all_df = pd.concat(dfs, ignore_index=True)
    all_df["intensity"] = pd.Categorical(all_df["intensity"], categories=intensities, ordered=True)
    all_df["causal_condition"] = pd.Categorical(all_df["causal_condition"], categories=causal_conditions, ordered=True)
    all_df = all_df.sort_values(by=["intensity", "causal_condition", "SID", "option"]).reset_index(drop=True)
    all_df = all_df[all_df["SID"] <= 9]
    return all_df
