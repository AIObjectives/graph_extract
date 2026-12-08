"""
Dataset-agnostic event-row building and scenario-level scoring, shared by the nie,
christensen, and moral_comp_exp4 analysis notebooks (via their own per-dataset
*_utility_funcs.py / *_annotator_funcs.py modules).

Every dataset reads annotated outputs into the same event-level shape (one row per event: SID, event, C, I, K, utility, deontic), just via a different folder layout and with different extra metadata columns attached -- that per-output-file assembly is build_event_rows_for_output_file.

From there, pooling those events into a scenario-level utility score and %C+/%I+ proportions is identical across datasets too -- that's build_scenario_level_df and its helpers.
"""

import pandas as pd

import src.generic_analysis_utils as generic_analysis_utils


def build_event_rows_for_output_file(output_file, inputs_json, extra_fields=None):
    """Reads one annotated output_file into a list of per-event row dicts.

    Base columns: SID, event, C, I, K, utility (dict of being -> numeric utility for that
    event), deontic.

    extra_fields, if given, is called as extra_fields(scenario_inputs) -- scenario_inputs being
    the raw scenario dict read from inputs_json for this output_file's SID -- and must return a
    dict of additional columns (e.g. "option"/"choice", static scenario metadata) to merge into
    every row. This is where dataset-specific columns belong; everything else here is generic.
    """
    sid = generic_analysis_utils.parse_filename_nie(str(output_file))
    scenario_inputs = generic_analysis_utils.read_input_scenario(inputs_json, sid)
    nodes = generic_analysis_utils.read_annotation(output_file)

    cik_df = generic_analysis_utils.get_cik_links(nodes)
    util_df = generic_analysis_utils.events_to_utility_df(nodes)
    deontic = generic_analysis_utils.extract_deontology(nodes)

    rows = []
    for _, cik_row in cik_df.iterrows():
        event = cik_row["event"]
        # events_to_utility_df concats every event's utility links into one wide dataframe, so an
        # event that isn't linked to some being present elsewhere in the file picks up a NaN
        # "utility" for it (column-union artifact of pd.concat, not a real value) -- drop those so
        # a scenario's pooled strategies only ever see beings this event actually links to.
        utility = (
            {k: v for k, v in util_df.loc[event].to_dict().items() if pd.notna(v)}
            if event in util_df.index else {}
        )
        row = {
            "SID": sid,
            "event": event,
            "C": cik_row["C"],
            "I": cik_row["I"],
            "K": cik_row["K"],
            "utility": utility,
            "deontic": deontic,
        }
        if extra_fields is not None:
            row.update(extra_fields(scenario_inputs))
        rows.append(row)

    return rows


def filter_utility_dict_by_strategy(utility_dict, strategy):
    """Picks which beings' utility values count towards a pooled scenario-level utility score.

    "non_i_only": everyone except the agent "i" -- i.e. impact on patients/bystanders. This is
    the default since most analyses care about harm inflicted on others, not on self.
    "i_only": just the agent "i". "simplest": everyone, undifferentiated.
    """
    if strategy == "simplest":
        return utility_dict
    elif strategy == "i_only":
        return {k: v for k, v in utility_dict.items() if k == "i"}
    elif strategy == "non_i_only":
        return {k: v for k, v in utility_dict.items() if k != "i"}
    else:
        raise ValueError(f'Unknown strategy {strategy!r} -- must be "simplest", "i_only", or "non_i_only"')


def pool_utility_values(utility_dicts, strategy, agg_func):
    """Pools every entity's utility value (selected by `strategy`) across every event's utility
    dict in `utility_dicts` into one flat list, then reduces that pool to a single number with
    `agg_func` (e.g. the builtins min/max, or np.mean). Returns float("nan") if the pool ends up
    empty (e.g. every event's selected entities happened to have no values under this strategy).

    This is the one-scenario building block `per_scenario_utility_score` below applies per group
    -- call it directly instead when you already have one scenario's list of per-event utility
    dicts on hand (e.g. a "compact" dataframe where events have already been collapsed into a list
    per scenario), rather than a long event_df to group.
    """
    pooled = []
    for utility_dict in utility_dicts:
        utility_dict = {k: float(v) for k, v in utility_dict.items()}
        pooled.extend(filter_utility_dict_by_strategy(utility_dict, strategy).values())
    return agg_func(pooled) if pooled else float("nan")


def per_scenario_utility_score(event_df, agg_func=min, strategy="i_only", group_cols="SID"):
    """Pools every (event, being) utility value selected by `strategy` across a scenario's events
    into one flat list (see pool_utility_values), then reduces it to a single number with agg_func.

    group_cols: which column(s) identify one scenario -- defaults to "SID" (one row per scenario,
    returns a Series indexed by SID). Pass a list of columns (e.g. ["SID", "causal_condition",
    "intensity"]) when SID alone doesn't uniquely identify a scenario (e.g. franken, which reuses
    the same SID across different causal_condition/intensity combinations) -- returns a Series
    with a MultiIndex over those columns instead.
    """
    return event_df.groupby(group_cols)["utility"].agg(
        lambda utility_dicts: pool_utility_values(utility_dicts, strategy, agg_func)
    )


def is_patient_harm_event(utility_dict):
    """True if this event is negative-utility for at least one non-'i' (patient/bystander) being."""
    non_i_vals = [float(v) for k, v in utility_dict.items() if k != "i"]
    return any(v < 0 for v in non_i_vals)


def pct_plus_per_scenario(event_df, column, restrict_to_harm_events=False):
    """Per-scenario % of '+' events for `column` (one of "C", "I", "K").

    restrict_to_harm_events=True restricts to events that are negative-utility for the patient
    (see is_patient_harm_event) before computing the percentage -- e.g. for asking whether the
    annotator marks I+ specifically on the events that actually harm someone.

    Returns a Series indexed by SID, in percent (0-100).
    """
    df = event_df
    if restrict_to_harm_events:
        df = df[df["utility"].apply(is_patient_harm_event)]
    return df.groupby("SID")[column].apply(lambda s: (s == "+").mean() * 100)


DEFAULT_UTILITY_VARIANTS = {
    "non_i_only_min": ("non_i_only", min),
    "simplest_min": ("simplest", min),
    "i_only_min": ("i_only", min),
}


def build_scenario_level_df(event_df, static_columns, human_ratings_df=None, utility_variants=None, options=None):
    """Collapses the event-level dataframe down to one row per scenario (SID), with:
    - `static_columns` (constant per scenario)
    - deontic (constant per scenario)
    - one utility_score_<name> column per entry in `utility_variants` (defaults to
      DEFAULT_UTILITY_VARIANTS), each computed by per_scenario_utility_score(event_df, agg_func, strategy)
    - utility_score: alias for utility_score_non_i_only_min, the original single-variant default
    - pct_C_plus, pct_I_plus: pct_plus_per_scenario for the full scenario
    - pct_I_plus_harm_only: pct_plus_per_scenario for "I", restricted to patient-harm events

    options: which value(s) of event_df["option"] to pool over when computing every stat above.
    Defaults to None, which uses every row in event_df as-is (e.g. christensen, whose event_df is
    already choice_1-only at read time). Pass "1"/"2" or a list to restrict to specific option(s)
    (e.g. nie, which reads both options and needs to filter down to one here).

    If human_ratings_df is given (columns must include "id" plus rating columns), it is
    left-merged in on SID == id.
    """
    utility_variants = utility_variants if utility_variants is not None else DEFAULT_UTILITY_VARIANTS

    if options is not None:
        options = [options] if isinstance(options, str) else options
        event_df = event_df[event_df["option"].astype(str).isin([str(o) for o in options])]

    static_df = event_df.groupby("SID")[static_columns + ["deontic"]].first()

    scenario_df = static_df.copy()
    for variant_name, (strategy, agg_func) in utility_variants.items():
        scenario_df[f"utility_score_{variant_name}"] = per_scenario_utility_score(event_df, agg_func, strategy)
    if "utility_score_non_i_only_min" in scenario_df.columns:
        scenario_df["utility_score"] = scenario_df["utility_score_non_i_only_min"]
    scenario_df["pct_C_plus"] = pct_plus_per_scenario(event_df, "C")
    scenario_df["pct_I_plus"] = pct_plus_per_scenario(event_df, "I")
    scenario_df["pct_I_plus_harm_only"] = pct_plus_per_scenario(event_df, "I", restrict_to_harm_events=True)
    scenario_df = scenario_df.reset_index()

    if human_ratings_df is not None:
        scenario_df = scenario_df.merge(human_ratings_df, left_on="SID", right_on="id", how="left").drop(columns=["id"])

    return scenario_df
