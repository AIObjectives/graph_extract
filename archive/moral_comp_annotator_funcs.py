"""Shared data-loading/reshaping helpers for the moral_comp_exp4 analysis notebooks.

Event-row assembly is dataset-agnostic and lives in analysis/generic_scenario_scoring.py (shared
with nie and christensen) -- this module only supplies the moral_comp_exp4-specific folder layout
and metadata columns. All plotting lives in src/generic_analysis_utils.py.
"""

from pathlib import Path
import pandas as pd

import analysis.generic_scenario_scoring as generic_scenario_scoring

STATIC_SCENARIO_COLUMNS = ["scenario_title", "deontology_level", "utility_level"]

SCENARIO_NAMES = [
    "brother", "bully", "endowment", "garden", "giftcard",
    "lifeboat_number", "medication", "robinhood", "ropeladder", "servicedog",
]


def read_moral_comp_exp4_scenario(scenario_name, inputs_dir, outputs_dir, choices=("1", "2")):
    """Reads every annotated choice output for one moral_comp_exp4 scenario (e.g. "brother")
    into an event-level dataframe.

    Args:
    scenario_name: scenario name, e.g. "brother"
    inputs_dir: path to scenarios_inputs/moral_comp_exp4/
    outputs_dir: path to annotated_outputs/moral_comp_exp4/
    choices: which options' annotated outputs to read; defaults to both ("1", "2")
    Returns:
    pd.DataFrame with one row per (SID, choice, event): columns scenario, SID, choice, event,
    C, I, K, utility (dict of being -> numeric utility for that event), deontic, plus
    STATIC_SCENARIO_COLUMNS.
    """
    inputs_json = Path(inputs_dir) / f"{scenario_name}.json"
    scenario_outputs_dir = Path(outputs_dir) / scenario_name

    rows = []
    for choice in choices:
        for output_file in sorted(scenario_outputs_dir.glob(f"{scenario_name}_*_choice_{choice}.json")):
            rows.extend(generic_scenario_scoring.build_event_rows_for_output_file(
                output_file, str(inputs_json),
                extra_fields=lambda scenario_inputs: {
                    "scenario": scenario_name,
                    "choice": choice,
                    **{col: scenario_inputs.get(col) for col in STATIC_SCENARIO_COLUMNS},
                },
            ))

    return pd.DataFrame(rows)


def read_all_moral_comp_exp4_scenarios(inputs_dir, outputs_dir, scenario_names=None, choices=("1", "2")):
    """Reads every moral_comp_exp4 scenario's annotated outputs into one event-level dataframe,
    one row per (scenario, SID, choice, event).

    scenario_names defaults to SCENARIO_NAMES (all 10 scenarios).
    """
    scenario_names = scenario_names if scenario_names is not None else SCENARIO_NAMES
    scenario_dfs = [
        read_moral_comp_exp4_scenario(name, inputs_dir, outputs_dir, choices=choices)
        for name in scenario_names
    ]
    return pd.concat(scenario_dfs, ignore_index=True)
