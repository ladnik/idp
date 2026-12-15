from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from tools.models.config import config
from tools.models.replay import ReplayJob, ReplaySettings
from tools.models.scenario import Scenario, ScenarioReference
from tools.models.variant import (
    VAR_FS,
    VAR_FS_RBT,
    VAR_PT_DEFAULT,
    VAR_PT_DEFAULT_RBT,
    VAR_PT_TUNED,
    VAR_PT_TUNED_RBT,
    VAR_RS,
    VAR_RS_RBT,
    VAR_SA_DEFAULT,
    VAR_SA_DEFAULT_RBT,
    VAR_SA_HIGH_INITTEMP,
    VAR_SA_HIGH_INITTEMP_RBT,
    VARS_SA_LEVEL_MAPPING_CHANGES,
    VARS_SA_LEVEL_VARIANCE_SWEEP,
    Variant,
)
from tools.plotting.plot import (
    chosen_value_vs_tuning_phase,
    column_vs_budget,
    parameter_change_plot,
    plot_for_each_scenario,
    rank_of_chosen_bar_plot,
    ratio_box_plot,
    runtime_histogram,
    selection_ratio_heatmap,
)

# Callable plotting function on list of scenarios and output path. Return value None.
PlotFn = Callable[[list[Scenario], Path], None]


@dataclass(frozen=True)
class Comparison:
    """Represents a comparison of different Variants on a given list of Scenarios and which plots to produce."""

    label: str
    scenario_references: list[ScenarioReference]
    variants: list[Variant]
    plots: dict[str, PlotFn]

    @property
    def output(self) -> Path:
        return config.analysis_dir / self.label

    def replay_jobs(self, settings: ReplaySettings) -> list[ReplayJob]:
        jobs = []
        for scenario in self.scenario_references:
            replay_input = scenario.replay_input
            for variant in self.variants:
                for budget in variant.budgets:
                    filename_stem = variant.filename_stem(
                        budget, replay_input.search_space_size
                    )
                    outfile = scenario.results_dir / f"{filename_stem}.csv"
                    cmd = variant.build_cmd(
                        budget,
                        replay_input,
                        settings,
                        outfile.with_suffix(".csv.progress"),
                    )
                    jobs.append(ReplayJob(cmd, outfile))
        return jobs

    def load(self) -> list[Scenario]:
        return [
            Scenario.load(scenario_reference, self.variants)
            for scenario_reference in self.scenario_references
        ]


# Comparisons defined below

# ---------------------------------- SCENARIOS ----------------------------------
SCREF_EQUILIBRIUM = ScenarioReference(
    "equilibrium", "Equilibrium", config.measurements_dir / "equilibrium-cluster"
)

SCREF_EXPLODING_LIQUID = ScenarioReference(
    "exploding-liquid",
    "Exploding Liquid",
    config.measurements_dir / "exploding-liquid-cluster",
)

SCREF_HEATING_SPHERE = ScenarioReference(
    "heating-sphere",
    "Heating Sphere",
    config.measurements_dir / "heating-sphere-cluster",
)

SCREF_PARTICLE_MIXING = ScenarioReference(
    "particle-mixing",
    "Particle Mixing",
    config.measurements_dir / "particle-mixing-cluster",
)

SCREF_FALLING_DROP = ScenarioReference(
    "falling-drop",
    "Falling Drop",
    config.measurements_dir / "falling-drop-cluster",
)


SCREF_EQUILIBRIUM_LSS = ScenarioReference(
    "equilibrium-lss",
    "Equilibrium (LSS)",
    config.measurements_dir / "equilibrium-lss-cluster",
)

SCREF_EXPLODING_LIQUID_LSS = ScenarioReference(
    "exploding-liquid-lss",
    "Exploding Liquid (LSS)",
    config.measurements_dir / "exploding-liquid-lss-cluster",
)

SCREF_HEATING_SPHERE_LSS = ScenarioReference(
    "heating-sphere-lss",
    "Heating Sphere (LSS)",
    config.measurements_dir / "heating-sphere-lss-cluster",
)

SCREF_DROPLETS_IN_GAS_LSS = ScenarioReference(
    "droplets-in-gas-lss",
    "Droplets in Gas (LSS)",
    config.measurements_dir / "droplets-in-gas-lss-cluster",
)

SCREF_QUENCH_CONDENSATION_LSS = ScenarioReference(
    "quench-condensation-lss",
    "Quench Condensation (LSS)",
    config.measurements_dir / "quench-condensation-lss-cluster",
)

SCREF_DENSE_LIQUID_LSS = ScenarioReference(
    "dense-liquid-lss",
    "Dense Liquid (LSS)",
    config.measurements_dir / "dense-liquid-lss-cluster",
)


BASE_SCENARIOS = [
    SCREF_EQUILIBRIUM,
    SCREF_EXPLODING_LIQUID,
    SCREF_HEATING_SPHERE,
    SCREF_PARTICLE_MIXING,
    SCREF_FALLING_DROP,
]

CUSTOM_SCENARIOS = [
    SCREF_DROPLETS_IN_GAS_LSS,
    SCREF_QUENCH_CONDENSATION_LSS,
    SCREF_DENSE_LIQUID_LSS,
]

LSS_SCENARIOS = [
    SCREF_EQUILIBRIUM_LSS,
    SCREF_EXPLODING_LIQUID_LSS,
    SCREF_HEATING_SPHERE_LSS,
    SCREF_DROPLETS_IN_GAS_LSS,
    SCREF_QUENCH_CONDENSATION_LSS,
    SCREF_DENSE_LIQUID_LSS,
]

ALL_SCENARIOS = BASE_SCENARIOS + LSS_SCENARIOS

# ---------------------------------- STRATEGIES ----------------------------------
ALL_STRATEGIES = [
    VAR_SA_DEFAULT,
    VAR_SA_HIGH_INITTEMP,
    VAR_RS,
    VAR_FS,
    VAR_PT_DEFAULT,
    VAR_PT_TUNED,
]

ALL_STRATEGIES_RBT = [
    VAR_SA_DEFAULT_RBT,
    VAR_SA_HIGH_INITTEMP_RBT,
    VAR_RS_RBT,
    VAR_FS_RBT,
    VAR_PT_DEFAULT_RBT,
    VAR_PT_TUNED_RBT,
]

# ALL_STRATEGIES + ALL_STRATEGIES_RBT but nicely paired so that after var, always var+rbt comes next
ALL_STRATEGIES_RBT_PAIRS = [
    variant
    for pair in zip(ALL_STRATEGIES, ALL_STRATEGIES_RBT, strict=True)
    for variant in pair
]

# ---------------------------------- PLOTS ----------------------------------

p_mean_selection_ratio = partial(
    column_vs_budget,
    column="meanSelectionRatio",
    ylabel="Mean Selection Ratio",
    references={"Dynamic Oracle": 1.0},
)
p_cost_vs_dyn_oracle = partial(
    column_vs_budget,
    column="costVsDynOracle",
    ylabel="Total Cost / Dynamic Oracle",
    references={"Dynamic Oracle": 1.0},
)
p_cost_vs_dyn_oracle_rebuild = partial(
    column_vs_budget,
    column="costVsDynOracleWithRebuilds",
    ylabel="Total Cost / Dynamic Oracle (incl. Rebuilds)",
    references={"Dynamic Oracle": 1.0},
)
p_cost_vs_stat_oracle = partial(
    column_vs_budget,
    column="costVsStatOracle",
    ylabel="Total Cost / Static Oracle",
    references={"Static Oracle": 1.0},
)
p_rank_of_chosen = partial(rank_of_chosen_bar_plot)
p_chosen_vs_phase = partial(chosen_value_vs_tuning_phase)
p_heatmap_selection_ratio = partial(plot_for_each_scenario, selection_ratio_heatmap)
p_runtime_histogram = partial(runtime_histogram)


def construct_plots_dict(variants: list[Variant]) -> dict[str, PlotFn]:
    return {
        "mean-selection-ratio": partial(p_mean_selection_ratio, variants=variants),
        "cost-vs-dyn-oracle": partial(p_cost_vs_dyn_oracle, variants=variants),
        "cost-vs-dyn-oracle-rebuild": partial(
            p_cost_vs_dyn_oracle_rebuild, variants=variants
        ),
        "cost-vs-stat-oracle": partial(p_cost_vs_stat_oracle, variants=variants),
        "chosen-vs-phase-b10": partial(p_chosen_vs_phase, variants=variants, budget=10),
        "chosen-vs-phase-b20": partial(p_chosen_vs_phase, variants=variants, budget=20),
        "chosen-vs-phase-b30": partial(p_chosen_vs_phase, variants=variants, budget=30),
        "chosen-vs-phase-b40": partial(p_chosen_vs_phase, variants=variants, budget=40),
        "chosen-vs-phase-b50": partial(p_chosen_vs_phase, variants=variants, budget=50),
        # "heatmap-selection-ratio": partial(
        #     p_heatmap_selection_ratio, variants=variants
        # ),
        "rank-of-chosen": partial(p_rank_of_chosen, variants=variants),
    }


# ---------------------------------- COMPARISONS ----------------------------------

VARIANT_COMPARISONS = {
    "all-strategy-comparison": Comparison(
        "all-strategy-comparison",
        BASE_SCENARIOS,
        ALL_STRATEGIES_RBT_PAIRS,
        construct_plots_dict(ALL_STRATEGIES_RBT_PAIRS),
    ),
    "sa-fs-comparison": Comparison(
        "sa-fs-comparison",
        BASE_SCENARIOS,
        [VAR_SA_DEFAULT, VAR_FS],
        construct_plots_dict([VAR_SA_DEFAULT, VAR_FS]),
    ),
    "sa-rs-comparison": Comparison(
        "sa-rs-comparison",
        BASE_SCENARIOS,
        [VAR_SA_DEFAULT, VAR_RS],
        construct_plots_dict([VAR_SA_DEFAULT, VAR_RS]),
    ),
    "sa-rs-rbt-comparison": Comparison(
        "sa-rs-rbt-comparison",
        BASE_SCENARIOS,
        [VAR_SA_DEFAULT, VAR_SA_DEFAULT_RBT, VAR_RS, VAR_RS_RBT],
        construct_plots_dict([VAR_SA_DEFAULT, VAR_SA_DEFAULT_RBT, VAR_RS, VAR_RS_RBT]),
    ),
    "sa-pt-comparison": Comparison(
        "sa-pt-comparison",
        BASE_SCENARIOS,
        [VAR_SA_DEFAULT, VAR_PT_DEFAULT, VAR_PT_TUNED],
        construct_plots_dict([VAR_SA_DEFAULT, VAR_PT_DEFAULT, VAR_PT_TUNED]),
    ),
    "sa-pt-rbt-comparison": Comparison(
        "sa-pt-rbt-comparison",
        BASE_SCENARIOS,
        [
            VAR_SA_DEFAULT,
            VAR_SA_DEFAULT_RBT,
            VAR_PT_DEFAULT,
            VAR_PT_DEFAULT_RBT,
            VAR_PT_TUNED,
            VAR_PT_TUNED_RBT,
        ],
        construct_plots_dict(
            [
                VAR_SA_DEFAULT,
                VAR_SA_DEFAULT_RBT,
                VAR_PT_DEFAULT,
                VAR_PT_DEFAULT_RBT,
                VAR_PT_TUNED,
                VAR_PT_TUNED_RBT,
            ]
        ),
    ),
    "sa-param-comparison": Comparison(
        "sa-param-comparison",
        BASE_SCENARIOS,
        [VAR_SA_DEFAULT, VAR_SA_HIGH_INITTEMP],
        construct_plots_dict([VAR_SA_DEFAULT, VAR_SA_HIGH_INITTEMP]),
    ),
    "sa-rs-rbt-lss-comparison": Comparison(
        "sa-rs-rbt-lss-comparison",
        LSS_SCENARIOS,
        [VAR_SA_DEFAULT, VAR_SA_DEFAULT_RBT, VAR_RS, VAR_RS_RBT],
        construct_plots_dict([VAR_SA_DEFAULT, VAR_SA_DEFAULT_RBT, VAR_RS, VAR_RS_RBT]),
    ),
    "sa-pt-lss-comparison": Comparison(
        "sa-pt-lss-comparison",
        LSS_SCENARIOS,
        [VAR_SA_DEFAULT, VAR_PT_DEFAULT, VAR_PT_TUNED],
        construct_plots_dict([VAR_SA_DEFAULT, VAR_PT_DEFAULT, VAR_PT_TUNED]),
    ),
    "sa-pt-rbt-lss-comparison": Comparison(
        "sa-pt-rbt-lss-comparison",
        LSS_SCENARIOS,
        [
            VAR_SA_DEFAULT,
            VAR_SA_DEFAULT_RBT,
            VAR_PT_DEFAULT,
            VAR_PT_DEFAULT_RBT,
            VAR_PT_TUNED,
            VAR_PT_TUNED_RBT,
        ],
        construct_plots_dict(
            [
                VAR_SA_DEFAULT,
                VAR_SA_DEFAULT_RBT,
                VAR_PT_DEFAULT,
                VAR_PT_DEFAULT_RBT,
                VAR_PT_TUNED,
                VAR_PT_TUNED_RBT,
            ]
        ),
    ),
}

PARAM_COMPARISONS = {
    "sa-level-variance-base-comparison": Comparison(
        "sa-level-variance-comparison",
        BASE_SCENARIOS,
        list(VARS_SA_LEVEL_VARIANCE_SWEEP.values()),
        {
            "level-variance": partial(
                parameter_change_plot,
                metrics={
                    "costVsDynOracle": "Total Cost / Dynamic Oracle",
                    "costVsDynOracleWithRebuilds": "Total Cost / Dynamic Oracle (incl. Rebuilds)",
                    "tuningVsDynOracle": "Tuning Cost / Dynamic Oracle",
                    "meanSelectionRatio": "Mean Selection Ratio",
                },
                sweep_range=VARS_SA_LEVEL_VARIANCE_SWEEP,
                parameter_label="Level Variance",
                budgets=[5, 10, 20, 50],
            ),
            "level-variance-ratio": partial(
                ratio_box_plot,
                variants=list(VARS_SA_LEVEL_VARIANCE_SWEEP.values()),
                column="costVsDynOracleWithRebuilds",
                ylabel="Cost vs. Current Implementation",
                xlabel="Level Variance",
                reference=VARS_SA_LEVEL_VARIANCE_SWEEP[0.75],
                budgets=[5, 10, 20, 50],
                tick_label=lambda v: (
                    f"{float(v.label.removeprefix('Simulated-Annealing (Var ').removesuffix(')'))}"
                ),
            ),
        },
    ),
    "sa-level-variance-lss-comparison": Comparison(
        "sa-level-variance-lss-comparison",
        LSS_SCENARIOS,
        list(VARS_SA_LEVEL_VARIANCE_SWEEP.values()),
        {
            "level-variance": partial(
                parameter_change_plot,
                metrics={
                    "costVsDynOracle": "Total Cost / Dynamic Oracle",
                    "costVsDynOracleWithRebuilds": "Total Cost / Dynamic Oracle (incl. Rebuilds)",
                    "tuningVsDynOracle": "Tuning Cost / Dynamic Oracle",
                    "meanSelectionRatio": "Mean Selection Ratio",
                },
                sweep_range=VARS_SA_LEVEL_VARIANCE_SWEEP,
                parameter_label="Level Variance",
                budgets=[5, 10, 20, 50],
            ),
            "level-variance-ratio": partial(
                ratio_box_plot,
                variants=list(VARS_SA_LEVEL_VARIANCE_SWEEP.values()),
                column="costVsDynOracleWithRebuilds",
                ylabel="Cost vs. Current Implementation",
                xlabel="Level Variance",
                reference=VARS_SA_LEVEL_VARIANCE_SWEEP[0.75],
                budgets=[5, 10, 20, 50],
                tick_label=lambda v: (
                    f"{v.label.removeprefix('Simulated-Annealing (Var ').removesuffix(')')}"
                ),
            ),
        },
    ),
    "sa-level-mapping-comparison": Comparison(
        "sa-level-mapping-comparison",
        LSS_SCENARIOS,
        list(VARS_SA_LEVEL_MAPPING_CHANGES.values()),
        {
            "mean-selection-ratio": partial(
                p_mean_selection_ratio,
                variants=list(VARS_SA_LEVEL_MAPPING_CHANGES.values()),
            ),
            "cost-vs-dyn-oracle": partial(
                p_cost_vs_dyn_oracle,
                variants=list(VARS_SA_LEVEL_MAPPING_CHANGES.values()),
            ),
            "cost-vs-dyn-oracle-rebuild": partial(
                p_cost_vs_dyn_oracle_rebuild,
                variants=list(VARS_SA_LEVEL_MAPPING_CHANGES.values()),
            ),
            "cost-vs-stat-oracle": partial(
                p_cost_vs_stat_oracle,
                variants=list(VARS_SA_LEVEL_MAPPING_CHANGES.values()),
            ),
            "level-mapping-ratio": partial(
                ratio_box_plot,
                variants=list(VARS_SA_LEVEL_MAPPING_CHANGES.values()),
                column="costVsDynOracleWithRebuilds",
                ylabel="Cost vs. Current Implementation",
                xlabel="Level Mapping",
                reference=VARS_SA_LEVEL_MAPPING_CHANGES["current"],
                budgets=[5, 10, 20, 50, 100],
                tick_label=lambda v: (
                    f"{v.label.removeprefix('Simulated-Annealing (Mapping ').removesuffix(')')}"
                ),
                labels_slanted=True,
            ),
            "level-mapping-rebuilds": partial(
                column_vs_budget,
                column="containerRebuildsPerPhase",
                ylabel="Container Rebuilds per Phase",
                variants=list(VARS_SA_LEVEL_MAPPING_CHANGES.values()),
            ),
        },
    ),
}

OTHER_COMPARISONS = {
    "sa-param-lss-comparison": Comparison(
        "sa-param-lss-comparison",
        LSS_SCENARIOS,
        [VAR_SA_DEFAULT, VAR_SA_HIGH_INITTEMP],
        construct_plots_dict([VAR_SA_DEFAULT, VAR_SA_HIGH_INITTEMP]),
    ),
    "search-space-histogram": Comparison(
        "search-space-histogram",
        ALL_SCENARIOS,
        [VAR_FS],
        {"runtime-histogram": runtime_histogram},
    ),
}

ALL_COMPARISONS = VARIANT_COMPARISONS | PARAM_COMPARISONS | OTHER_COMPARISONS
