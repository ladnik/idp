from collections.abc import Callable
from functools import partial
from pathlib import Path

import matplotlib as mpl
import numpy as np
import pandas as pd

from tools.models.scenario import Scenario
from tools.models.variant import Variant, with_rbt_strategy
from tools.plotting.style import (
    PlotFn,
    draw_reference,
    heatmap_plot,
    layout,
    line_plot,
    stacked_bar_plot,
)

# buckets and labels for rankOfChosen bar plots
RANK_BUCKETS = [-0.5, 0.5, 2.5, 9.5, np.inf]
RANK_LABELS = ["Optimum", "Rank 1-2", "Rank 3-9", "Other"]


def variant_rows(plot_fn: PlotFn, with_rbt: bool) -> list[PlotFn]:
    """Helper to add second row with rule based tuning variants."""
    if not with_rbt:
        return [plot_fn]
    return [plot_fn, lambda ax, variant: plot_fn(ax, with_rbt_strategy(variant))]


def plot_for_each_scenario(
    plot: Callable[..., None],
    scenarios: list[Scenario],
    outfile: Path,
    variants: list[Variant],
    **kwargs,
) -> None:
    """Calls a plot for all scenarios individually. Written to one file per scenario."""
    for scenario in scenarios:
        key = scenario.scenario_reference.scenario_key
        plot(
            scenario,
            outfile.with_stem(f"{outfile.stem}-{key}"),
            variants=variants,
            **kwargs,
        )


def column_vs_budget(
    scenarios: list[Scenario],
    outfile: Path,
    variants: list[Variant],
    column: str,
    ylabel: str,
    references: dict[str, float] | None = None,
    band_bounds: tuple[float, float] | None = (0.25, 0.75),
    legend_columns: int = 6,
) -> None:
    """Plots given column (aggregated) over all budgets."""

    def draw(ax, scenario: Scenario) -> None:
        line_plot(
            ax, scenario.aggregated_phases, column, "budget", variants, band_bounds
        )
        draw_reference(ax, references or {})

    layout(
        scenarios,
        draw,
        outfile,
        title=lambda scenario: scenario.scenario_reference.scenario_title,
        xlabel="Budget",
        ylabel=ylabel,
        sharey=False,
        legend_columns=legend_columns,
    )


def chosen_value_vs_tuning_phase(
    scenarios: list[Scenario], outfile: Path, variants: list[Variant], budget: int
) -> None:
    """Plots value of chosen configuration per tuning phase for a given budget."""

    def draw(ax, scenario: Scenario) -> None:
        phases = scenario.tuning_phases
        full_budget = scenario.scenario_reference.replay_input.search_space_size
        line_plot(
            ax,
            phases[phases.budget.isin([budget, full_budget])],
            "chosenValueRecorded",
            "phaseIndex",
            variants,
        )
        optimum = phases.drop_duplicates("phaseIndex").set_index("phaseIndex")
        draw_reference(ax, {"Optimum": optimum["optimalValue"].sort_index()})

    layout(
        scenarios,
        draw,
        outfile,
        title=lambda scenario: scenario.scenario_reference.scenario_title,
        xlabel="Tuning Phase",
        ylabel=f"Chosen Value @ Budget {budget}",
        sharey=False,
    )


def rank_of_chosen_bar_plot(
    scenarios: list[Scenario],
    outfile: Path,
    variants: list[Variant],
    with_rbt: bool = False,
) -> None:
    """Plots rank of chosen configuration over all budgets."""
    colors = dict(zip(RANK_LABELS, mpl.color_sequences["tab10"], strict=False))

    def draw(ax, variant: Variant, scenario: Scenario) -> None:
        phases = scenario.tuning_phases[scenario.tuning_phases.label == variant.label]
        buckets = pd.cut(phases["rankOfChosen"], RANK_BUCKETS, labels=RANK_LABELS)
        shares = pd.crosstab(phases["budget"], buckets, normalize="index").reindex(
            columns=RANK_LABELS, fill_value=0
        )
        stacked_bar_plot(
            ax,
            shares,
            {
                label: {"color": colors[label], "label": label, "width": 0.5}
                for label in RANK_LABELS
            },
        )

    rows = [
        row
        for scenario in scenarios
        for row in variant_rows(partial(draw, scenario=scenario), with_rbt)
    ]

    ylabels = [
        label
        for scenario in scenarios
        for label in (
            [
                scenario.scenario_reference.scenario_title,
                f"{scenario.scenario_reference.scenario_title} (+RBT)",
            ]
            if with_rbt
            else [scenario.scenario_reference.scenario_title]
        )
    ]

    layout(
        variants,
        rows,
        outfile,
        title=lambda variant: variant.label,
        xlabel="Budget",
        ylabel=ylabels,
        size=(5, 4),
    )


def selection_ratio_heatmap(
    scenario: Scenario,
    outfile: Path,
    variants: list[Variant],
    with_rbt: bool = False,
) -> None:
    """Plots heatmap of median selection ratio per tuning phase and budget."""

    def draw(ax, variant: Variant) -> None:
        phases = scenario.tuning_phases[scenario.tuning_phases.label == variant.label]
        matrix = phases.pivot_table(
            index="phaseIndex",
            columns="budget",
            values="selectionRatio",
            aggfunc="median",
        )
        heatmap_plot(ax, matrix, {"vmin": 0, "vmax": 1})

    layout(
        variants,
        variant_rows(draw, with_rbt),
        outfile,
        title=lambda variant: variant.label,
        xlabel="Budget",
        ylabel=["Tuning Phase", "Tuning Phase (+RBT)"] if with_rbt else "Tuning Phase",
        size=(5, 4),
        sharex=False,
        suptitle=scenario.scenario_reference.scenario_title,
        colorbar_label="Median Selection Ratio",
    )


def runtime_histogram(
    scenarios: list[Scenario],
    outfile: Path,
    num_bins: int = 40,
) -> None:
    """Plots a histogram of configuration runtimes, relative to the optimum of their respective tuning phase."""

    def draw(ax, scenario: Scenario) -> None:
        runtimes = scenario.scenario_reference.relative_runtimes

        # create linear bin boundaries
        bins = np.linspace(1.0, runtimes["relativeValue"].max(), num_bins + 1)

        ax.hist(
            runtimes["relativeValue"],
            bins=bins,
            color="gray",
        )

        ax.set_xscale("log")

    layout(
        scenarios,
        draw,
        outfile,
        title=lambda scenario: scenario.scenario_reference.scenario_title,
        xlabel="Runtime Relative to Optimum",
        ylabel="Configurations per Tuning Phase",
        sharex=False,
        sharey=False,
        legend_columns=4,
    )


def parameter_change_plot(
    scenarios: list[Scenario],
    outfile: Path,
    metrics: dict[str, str],
    sweep_range: dict[float, Variant],
    parameter_label: str,
    budgets: list[int],
) -> None:
    """Plots a set of given metrics across a sweep of a parameter value, each budget is plotted as a separate line."""

    def draw(ax, metric: str, scenario: Scenario) -> None:
        data = scenario.aggregated_phases
        values = sorted(sweep_range)

        for budget in budgets:
            median, lower_quantile, upper_quantile = [], [], []
            for value in values:
                runs = data[
                    (data.label == sweep_range[value].label) & (data.budget == budget)
                ][metric]
                median.append(runs.median())
                lower_quantile.append(runs.quantile(0.25))
                upper_quantile.append(runs.quantile(0.75))

            (line,) = ax.plot(values, median, marker="o", label=f"Budget {budget}")
            ax.fill_between(
                values,
                lower_quantile,
                upper_quantile,
                color=line.get_color(),
                alpha=0.2,
                linewidth=0,
            )
        ax.set_xscale("log")

    layout(
        list(metrics),
        [partial(draw, scenario=scenario) for scenario in scenarios],
        outfile,
        title=lambda metric: metrics[metric],
        xlabel=parameter_label,
        ylabel=[scenario.scenario_reference.scenario_title for scenario in scenarios],
        size=(6, 4),
        sharey=False,
        sharex=False,
    )


def ratio_box_plot(
    scenarios: list[Scenario],
    outfile: Path,
    variants: list[Variant],
    column: str,
    ylabel: str,
    xlabel: str,
    reference: Variant,
    budgets: list[int],
    tick_label: Callable[[Variant], str] = lambda variant: variant.label,
    labels_slanted: bool = False,
) -> None:
    """Box plot of cost ratio for variants vs. reference. Data from all given scenarios is combined."""
    # reference is 1, exclude to save space on x axis
    shown_variants = [v for v in variants if v != reference]

    def compute_ratios(
        scenarios: list[Scenario],
        variant: Variant,
        reference: Variant,
        budget: int,
        column: str,
    ) -> np.ndarray:
        out = []
        for scenario in scenarios:
            data = scenario.aggregated_phases
            data = data[data.budget == budget]
            var_data = data[data.label == variant.label].set_index("seed")[column]
            ref_data = data[data.label == reference.label].set_index("seed")[column]
            ratio = var_data / ref_data.reindex(var_data.index)

            # compute geometric mean so that e.g. a variant 2x faster in one seed and 2x slower in another has mean 1
            out.append(float(np.exp(np.log(ratio).mean())))
        return np.array(out)

    def draw(ax, budget: int) -> None:
        ratios = [
            compute_ratios(scenarios, v, reference, budget, column)
            for v in shown_variants
        ]
        positions = np.arange(len(shown_variants))
        ax.boxplot(
            ratios,
            positions=positions,
            widths=0.6,
            showfliers=False,
            boxprops={"color": "black"},
            medianprops={"color": "black"},
            whiskerprops={"color": "black"},
            capprops={"color": "black"},
        )

        # reference line
        draw_reference(ax, {"Current": 1.0}, show_legend=False)

        ax.set_xticks(
            positions,
            [tick_label(v) for v in shown_variants],
            fontsize=12,
            rotation=45 if labels_slanted else 0,
            ha="right" if labels_slanted else "center",
        )

    layout(
        budgets,
        draw,
        outfile,
        title=lambda budget: f"Budget {budget}",
        xlabel=xlabel,
        ylabel=ylabel,
        size=(5.5, 5.5),
        sharey=False,
    )
