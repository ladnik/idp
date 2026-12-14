from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import pandas as pd

from tools.models.config import config
from tools.models.replay import ReplayInput, gather_single_file
from tools.models.variant import Variant


def dynamic_oracle_cost(tuning_phases: pd.DataFrame, tuning_interval: int) -> float:
    optimal_sum = tuning_phases.drop_duplicates("phaseIndex")["optimalValue"].sum()
    return float(tuning_interval * optimal_sum)


def static_oracle_cost(logfile: Path) -> float:
    for line in logfile.read_text().splitlines():
        if line.strip().startswith("static oracle:"):
            return float(line.split()[2])
    return float("nan")


def container_switch_cost(iteration_log: Path) -> float:
    """Computes cost of a single container switch in multiples of a phases optimal iteration time"""

    logdata = pd.read_csv(iteration_log, low_memory=False)
    is_tuning_iteration = logdata["inTuningPhase"].astype(str).str.lower() == "true"

    # number contiguous blocks of tuning and non-tuning iterations by shifting rows
    # down by one and comparing whether is_tuning_iteration and previous is_tuning_iteration differ
    logdata["phase"] = (is_tuning_iteration != is_tuning_iteration.shift()).cumsum()

    # now remove all non-tuning iterations, all remaining iterations have id of
    # their respective phase in column 'phase'
    logdata = logdata[is_tuning_iteration]

    config_columns = [
        "Container",
        "CellSizeFactor",
        "Traversal",
        "Load Estimator",
        "Data Layout",
        "Newton 3",
        "VectorizationPattern",
    ]
    container_columns = ["Container", "CellSizeFactor", "Load Estimator"]

    optimal_iteration_per_phase = (
        logdata.groupby(["phase", *config_columns])["computeInteractionsTotal[ns]"]
        .median()
        .groupby("phase")
        .min()
    )
    # note for every iteration the optimal value for that phase
    unit_scaling = logdata["phase"].map(optimal_iteration_per_phase)

    previous = logdata.groupby("phase")[config_columns].shift()
    valid = previous["Container"].notna()
    config_change = valid & (logdata[config_columns] != previous[config_columns]).any(
        axis=1
    )
    container_change = valid & (
        logdata[container_columns] != previous[container_columns]
    ).any(axis=1)

    tuning_normalized = logdata["tuning[ns]"] / unit_scaling
    rebuild_normalized = logdata["rebuildNeighborLists[ns]"] / unit_scaling

    return float(
        tuning_normalized[container_change].median()
        - tuning_normalized[valid & ~config_change].median()
        + rebuild_normalized[container_change].median()
        - rebuild_normalized[config_change & ~container_change].median()
    )


def aggregate_phases(
    tuning_phases: pd.DataFrame,
    dynamic_oracle: float,
    static_oracle: float,
    switch_cost: float = float("nan"),
) -> pd.DataFrame:
    """Aggregates the data in the dataframe s.t. only one row per unique (label, budget, seed) remains."""

    if "numContainerRebuilds" not in tuning_phases:
        tuning_phases = tuning_phases.assign(numContainerRebuilds=float("nan"))

    tuning_phases = tuning_phases.assign(
        switchCost=tuning_phases.numContainerRebuilds
        * switch_cost
        * tuning_phases.optimalValue
    )

    # mean = avg
    unique = tuning_phases.groupby(["label", "budget", "seed"]).agg(
        totalCost=("totalCost", "sum"),
        tuningCost=("tuningCost", "sum"),
        simulationCost=("simulationCost", "sum"),
        meanSelectionRatio=("selectionRatio", "mean"),
        worstSelectionRatio=("selectionRatio", "min"),
        meanRankOfChosen=("rankOfChosen", "mean"),
        optimumChosenPct=(
            "rankOfChosen",
            lambda r: (r == 0).mean(),
        ),  # how many of the chosen configurations were the optimum in that phase
    )
    unique["costVsDynOracle"] = unique["totalCost"] / dynamic_oracle
    unique["costVsStatOracle"] = unique["totalCost"] / static_oracle
    unique["tuningVsDynOracle"] = unique.tuningCost / dynamic_oracle
    unique["simulationVsDynOracle"] = unique.simulationCost / dynamic_oracle

    grouped_seed = tuning_phases.groupby(["label", "budget", "seed"])
    unique["containerRebuildsPerPhase"] = grouped_seed["numContainerRebuilds"].mean()
    unique["costVsDynOracleWithRebuilds"] = (
        unique.totalCost
        + grouped_seed["switchCost"].sum(
            min_count=1  # if all values are NaN, set sum to NaN
        )
    ) / dynamic_oracle

    return unique.reset_index()


def compute_relative_runtimes(tuning_log: Path) -> pd.DataFrame:
    """Compute value of each configuration relative to the optimum of that phase and the container used."""
    rows = []
    curr_phase = -1

    for line in tuning_log.read_text().splitlines():
        if line.startswith("reset"):
            curr_phase += 1
        elif line.startswith("evidence"):
            value = int(line.split()[1])
            match = re.search(r"Container: (\w+)", line)
            container = match.group(1) if match else ""
            rows.append((curr_phase, value, container))

    runtimes = pd.DataFrame(rows, columns=["phaseIndex", "value", "container"])
    optimal_values = runtimes.groupby("phaseIndex")["value"].transform("min")
    runtimes["relativeValue"] = runtimes["value"] / optimal_values
    return runtimes


@dataclass(frozen=True)
class ScenarioReference:
    """Represents a reference to a scenario."""

    scenario_key: str
    scenario_title: str
    measurements_dir: Path

    @property
    def results_dir(self) -> Path:
        return config.analysis_dir / "replays" / self.scenario_key

    @cached_property
    def replay_input(self) -> ReplayInput:
        # cached_property annotation makes this property be computed only once, then cached
        return ReplayInput.from_measurements(self.measurements_dir)

    @cached_property
    def relative_runtimes(self) -> pd.DataFrame:
        return compute_relative_runtimes(self.replay_input.tuning_log)

    @cached_property
    def switch_cost(self) -> float:
        return container_switch_cost(
            gather_single_file(self.measurements_dir, "*iterationPerformance*.csv")
        )


@dataclass(frozen=True)
class Scenario:
    """Represents the full-search run data of a single scenario."""

    scenario_reference: ScenarioReference

    tuning_phases: pd.DataFrame
    aggregated_phases: pd.DataFrame
    dynamic_oracle: float
    static_oracle: float

    @classmethod
    def load(
        cls,
        scenario_reference: ScenarioReference,
        variants: list[Variant],
    ) -> Scenario:
        """Loads replay data for a given scenario to keep for different plots."""
        replay_input = scenario_reference.replay_input
        search_space_size = replay_input.search_space_size

        resultfile_map = {
            (
                variant.label,
                variant.resolve_budget(budget, search_space_size),
            ): scenario_reference.results_dir
            / f"{variant.filename_stem(budget, search_space_size)}.csv"
            for variant in variants
            for budget in variant.budgets
        }

        missing_replays = [
            str(resultfile)
            for resultfile in resultfile_map.values()
            if not resultfile.exists()
        ]
        if len(missing_replays) > 0:
            raise FileNotFoundError(
                "Some replay results are missing. Run with option --replay). Missing files:\n"
                + "\n".join(missing_replays)
            )

        frames = []
        for (label, budget), path in resultfile_map.items():
            frame = pd.read_csv(path, comment="#")
            frame["label"] = label
            frame["budget"] = budget
            frames.append(frame)
        tuning_phases = pd.concat(frames, ignore_index=True)

        dynamic_oracle = dynamic_oracle_cost(
            tuning_phases, replay_input.tuning_interval
        )
        some_logfile = next(iter(resultfile_map.values())).with_suffix(".log")
        static_oracle = static_oracle_cost(some_logfile)

        switch_cost = (
            scenario_reference.switch_cost
            if "numContainerRebuilds" in tuning_phases
            else float("nan")
        )

        return cls(
            scenario_reference=scenario_reference,
            tuning_phases=tuning_phases,
            aggregated_phases=aggregate_phases(
                tuning_phases, dynamic_oracle, static_oracle, switch_cost
            ),
            dynamic_oracle=dynamic_oracle,
            static_oracle=static_oracle,
        )
