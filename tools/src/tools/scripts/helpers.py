import numpy as np
import pandas as pd
from tabulate import tabulate

from tools.models.comparison import ALL_COMPARISONS
from tools.models.scenario import Scenario

# Helpers for computations in an interactive python shell

# Example usage:
# from tools.scripts.helpers import *
# >>> sc = load("sa-level-variance-lss-comparison")
# >>> df = aggregate(sc)
# >>> r = ratios(df, "Simulated-Annealing (Var 0.75)")
# >>> ps = per_scenario(r)
# >>> pb = per_budget(ps)
# >>> ci = count_improvement(ps)
# >>> m=means(df, "costVsDynOracleWithRebuilds")
# >>> table(pb)
# ...
# >>> table(ci)
# ...
# >>> table(m)
# ...

LABEL_ORDER = {
    label: i
    for i, label in enumerate(
        dict.fromkeys(v.label for c in ALL_COMPARISONS.values() for v in c.variants)
    )
}


def load(comparison_name: str) -> list[Scenario]:
    return ALL_COMPARISONS[comparison_name].load()


def aggregate(scenarios: list[Scenario]) -> pd.DataFrame:
    frames = [
        s.aggregated_phases.assign(scenario=s.scenario_reference.scenario_title)
        for s in scenarios
    ]
    return pd.concat(frames)


def geomean(x: pd.Series) -> float:
    return float(np.exp(np.log(x).mean()))


def table(df: pd.DataFrame, round_digits: int = 2):
    if df.index.name == "label":
        df = df.sort_index(key=lambda labels: labels.map(LABEL_ORDER))

    rounded = df.round(round_digits)
    print(
        tabulate(rounded, headers=rounded.columns, tablefmt="github", numalign="center")
    )


def ratios(
    df: pd.DataFrame, reference_label: str, col: str = "costVsDynOracleWithRebuilds"
) -> pd.DataFrame:
    df_reference = df[df.label == reference_label]
    merged = df.merge(
        df_reference[["scenario", "budget", "seed", col]],
        on=["scenario", "budget", "seed"],
        suffixes=("_val", "_ref"),
    )
    merged["ratio"] = merged[col + "_val"] / merged[col + "_ref"]
    merged = merged.drop([col + "_val", col + "_ref"], axis=1)
    return merged


def per_scenario(ratios_df: pd.DataFrame) -> pd.Series:
    return ratios_df.groupby(["scenario", "label", "budget"]).ratio.agg(geomean)


def per_budget(per_scenario_series: pd.Series) -> pd.DataFrame | pd.Series:
    return (
        per_scenario_series.groupby(level=["label", "budget"])
        .agg(geomean)
        .unstack("budget")
    )


def count_improvement(per_scenario_series: pd.Series, threshold: float = 0.01):
    def better_lambda(x):
        (x < (1 - threshold)).sum()

    def worse_lambda(x):
        (x > (1 + threshold)).sum()

    return per_scenario_series.groupby(level=["label"]).agg(
        better=better_lambda, worse=worse_lambda, worst=max
    )


def means(df: pd.DataFrame, col: str = "costVsDynOracleWithRebuilds") -> pd.DataFrame:
    return df.groupby(["label", "budget"])[col].mean().unstack("budget")
