import os
from pathlib import Path
import argparse
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from matplotlib.patches import Patch
import pandas as pd
import numpy as np
import seaborn as sns
from matplotlib.lines import Line2D
from matplotlib.colors import to_rgba
from matplotlib import font_manager

# name of the framework
framework = "STOUT"

# configurations compared in errors_configs_plot and times_configs_plot (harmonic centrality):
# (label, method, k, l), where l is None for the methods that do not use it
CONFIGS = [
    ("MC-Exact ($k=100$)", "mc", 100, None),
    (rf"{framework}-HarmEW ($k=100$, $\ell=1$)", "ew", 100, 1),
    (rf"{framework}-HarmEW ($k=1000$, $\ell=1$)", "ew", 1000, 1),
    (rf"{framework}-HarmEW ($k=10000$, $\ell=1$)", "ew", 10000, 1),
    (rf"{framework}-HarmEW ($k=100$, $\ell=20$)", "ew", 100, 20),
    (rf"{framework}-HarmEW ($k=100$, $\ell=50$)", "ew", 100, 50),
    (rf"{framework}-HarmEW ($k=100$, $\ell=100$)", "ew", 100, 100),
]

# render all text with LaTeX
USE_LATEX = True

def configs_palette(colors):
    """
    Assigns a color to each configuration in CONFIGS: the MC color for MC, shades of purple for
    HarmonicEW with l = 1 (increasing k), shades of the HarmonicEW color for k = 100 (increasing l).
    """
    l1_configs = [label for label, method, k, l in CONFIGS if method == "ew" and l == 1]
    k100_configs = [label for label, method, k, l in CONFIGS if method == "ew" and k == 100 and l != 1]

    l1_shades = sns.light_palette(colors[4], n_colors=len(l1_configs) + 1)[1:]
    k100_shades = sns.light_palette(colors[1], n_colors=len(k100_configs) + 1)[1:]

    palette = {label: colors[0] for label, method, _, _ in CONFIGS if method == "mc"}
    palette.update(zip(l1_configs, l1_shades))
    palette.update(zip(k100_configs, k100_shades))
    return palette

def bold(text):
    """
    Returns the text so that it is rendered in bold: with LaTeX, fontweight="bold" is ignored,
    so the text must be wrapped in \\textbf{}.
    """
    return rf"\textbf{{{text}}}" if USE_LATEX else text

def sc(label):
    """
    Returns the label of a method with the name of the method in small caps (with LaTeX), leaving any parameters
    in parentheses, e.g. ($\\ell=20$), and any "/" between two names as they are.
    """
    if not USE_LATEX:
        return label
    name, sep, rest = label.partition(" (")
    return " / ".join(rf"\textsc{{{n}}}" for n in name.split(" / ")) + sep + rest

def add_title(fig, title, legend=None, fontsize=22, pad=None):
    """
    Adds a bold title at the top of the figure, above the legend if the figure has one above the subplots,
    otherwise above the titles of the subplots. pad is the space between them, as a fraction of the figure height
    (default: 0.01 above a legend, 0.03 above the titles of the subplots).
    """
    if pad is None:
        pad = 0.01 if legend is not None else 0.05
    title = rf"\textbf{{\boldmath {title}}}" if USE_LATEX else title
    fig.canvas.draw()
    to_fig = fig.transFigure.inverted()
    if legend is not None:
        top = legend.get_window_extent().transformed(to_fig).y1
    else:
        top = max(ax.title.get_window_extent().transformed(to_fig).y1 for ax in fig.axes if ax.get_visible() and ax.get_title())
    return fig.text(0.5, top + pad, title, ha="center", va="bottom", fontsize=fontsize, fontweight="bold")

def times_k_l_plot(plot_df, centrality, palette, n_threads, c, delta, methods_order, datasets_order, output_path, k_values=(20, 50, 100), l_values=(20, 50, 100), n_cols=3, title=None):
    """
    Creates a single figure with one bar subplot for each dataset showing the running times across different values of k
    (x axis). Colors encode the methods and, for the approximate methods, different luminances of the same color encode
    the different values of l. The exact method does not depend on l, so it has a single bar for each value of k.
    """

    # filter the dataframe by keeping only required data
    df = plot_df[
        (plot_df["Centrality"] == centrality) &
        (plot_df["n_threads"] == n_threads) &
        (plot_df["k"].isin(k_values))
    ]
    ew_mask = (df["Method"] == "ew") & (df["l"].isin(l_values))
    if centrality == "lin":
        ew_mask &= df["c"] == c
    pps_mask = (df["Method"] == "pps") & (df["l"].isin(l_values)) & (df["delta"] == delta)
    df = df[(df["Method"] == "mc") | ew_mask | pps_mask][["Dataset", "Method", "k", "l", "Time"]].copy()

    # map the names of the methods
    prefix = "Lin" if centrality == "lin" else "Harm"
    df["Method"] = df["Method"].map({"mc": "MC-Exact", "ew": f"{framework}-{prefix}EW", "pps": f"{framework}-{prefix}PPS"})
    df["k"] = df["k"].astype(int)
    k_order = [k for k in sorted(k_values) if k in set(df["k"])]

    # create a label for each combination of method and l (a single one for the exact method)
    def config_label(method, l):
        return method if method == "MC-Exact" else rf"{method} ($\ell={int(l)}$)"
    df["Config"] = [config_label(m, l) for m, l in zip(df["Method"], df["l"])]

    # order of the boxes and colors: the color of the method, with increasing luminance for increasing values of l
    configs_order = []
    config_palette = {}
    legend_rows = []
    for method in methods_order:
        if method == "MC-Exact":
            configs_order.append(method)
            config_palette[method] = palette[method]
            legend_rows.append([method])
        else:
            shades = sns.light_palette(palette[method], n_colors=len(l_values) + 1)[1:]
            row = []
            for l, shade in zip(sorted(l_values), shades):
                label = config_label(method, l)
                configs_order.append(label)
                config_palette[label] = shade
                row.append(label)
            legend_rows.append(row)

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # compute the number of rows for the subplots
    n_rows = int(np.ceil(len(datasets_order) / n_cols))

    # initialize the figure with the desired number of rows and columns
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 4 * n_rows), squeeze=False, layout="constrained")

    # add some space among rows
    fig.get_layout_engine().set(hspace=0.06)

    # flatten the array with the axes of the subplots
    axes = axes.flatten()

    # iterate over the subplots and datasets
    for i, (ax, dataset) in enumerate(zip(axes, datasets_order)):

        # extract the current dataset
        dataset_df = df[df["Dataset"] == dataset]

        # create the barplot: one group of bars per value of k, one bar per method and value of l
        sns.barplot(
            data=dataset_df,
            x="k",
            y="Time",
            hue="Config",
            errorbar="sd",
            order=k_order,
            hue_order=configs_order,
            palette=config_palette,
            ax=ax,
            saturation=1
        )

        # remove the legend: we want a single legend for all subplots on top of them
        if ax.get_legend() is not None:
            ax.get_legend().remove()

        # set title, axes labels and ticks
        ax.set_title(bold(dataset), fontsize=18, fontweight="bold")
        ax.set_xlabel(f"({chr(ord('a') + i)})", fontsize=18)
        ax.set_ylabel("")
        ax.tick_params(axis="both", which="both", labelsize=16)

        # set the y axis to log scale with the same range in all subplots, showing only powers of 10
        ax.set_yscale("log")
        ax.set_ylim(1e-3, 1e7)
        ax.yaxis.set_major_locator(ticker.LogLocator(base=10, numticks=20))
        ax.yaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
        ax.yaxis.set_minor_formatter(ticker.NullFormatter())

        # show the values of the y axis only in the first subplot of each row (all subplots share the same range)
        if i % n_cols != 0:
            ax.tick_params(axis="y", labelleft=False)

    # hide unused subplots if the grid is larger than the number of datasets
    for ax in axes[len(datasets_order):]:
        ax.set_visible(False)

    # set shared axes labels
    x_label = fig.supxlabel(r"Number of Sampled Possible Worlds $k$", fontsize=18)
    y_label = fig.supylabel("Time (s)", fontsize=18)

    # create a single, shared legend above all subplots, with one row per method and one column per value of l:
    # matplotlib fills legends column by column, so the handles are listed column by column, padding the shorter rows
    n_legend_cols = max(len(row) for row in legend_rows)
    handles = []
    for j in range(n_legend_cols):
        for row in legend_rows:
            if j < len(row):
                handles.append(Patch(facecolor=config_palette[row[j]], label=sc(row[j])))
            else:
                handles.append(Patch(visible=False, label=""))
    legend = fig.legend(
        handles=handles,
        title="Method",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=n_legend_cols,
        frameon=False,
        title_fontsize=18,
        fontsize=16
    )

    # add the title of the figure, if any
    extra_artists = [legend, x_label, y_label]
    if title is not None:
        extra_artists.append(add_title(fig, title, legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def times_configs_plot(plot_df, colors, n_threads, datasets_order, output_path, n_cols=3, title=None):
    """
    Creates a single figure with one bar subplot for each dataset comparing the running times (harmonic centrality) of:
    MC with k = 100, HarmonicEW with k = 10000 and l = 1, and HarmonicEW with k = 100 and l = 20, 50, 100.
    """

    # labels of the configurations, in the order they appear in the plot
    configs_order = [label for label, _, _, _ in CONFIGS]

    # colors of the configurations
    config_palette = configs_palette(colors)

    # filter the dataframe by keeping only required data
    df = plot_df[(plot_df["Centrality"] == "harmonic") & (plot_df["n_threads"] == n_threads)]
    config_dfs = []
    for label, method, k, l in CONFIGS:
        mask = (df["Method"] == method) & (df["k"] == k)
        if l is not None:
            mask &= df["l"] == l
        config_df = df[mask][["Dataset", "Time"]].copy()
        config_df["Config"] = label
        config_dfs.append(config_df)
    df = pd.concat(config_dfs, ignore_index=True)

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # compute the number of rows for the subplots
    n_rows = int(np.ceil(len(datasets_order) / n_cols))

    # initialize the figure with the desired number of rows and columns
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 4 * n_rows), squeeze=False, layout="constrained")

    # add some space among rows
    fig.get_layout_engine().set(hspace=0.06)

    # flatten the array with the axes of the subplots
    axes = axes.flatten()

    # iterate over the subplots and datasets
    for i, (ax, dataset) in enumerate(zip(axes, datasets_order)):

        # extract the current dataset
        dataset_df = df[df["Dataset"] == dataset]

        # create the barplot: one bar per configuration
        sns.barplot(
            data=dataset_df,
            x="Config",
            y="Time",
            hue="Config",
            errorbar="sd",
            order=configs_order,
            hue_order=configs_order,
            palette=config_palette,
            dodge=False,
            ax=ax,
            saturation=1
        )

        # remove the legend: we want a single legend for all subplots on top of them
        if ax.get_legend() is not None:
            ax.get_legend().remove()

        # set title, axes labels and ticks (the configurations are identified by the legend, not by the x ticks)
        ax.set_title(bold(dataset), fontsize=18, fontweight="bold")
        ax.set_xlabel(f"({chr(ord('a') + i)})", fontsize=18)
        ax.set_ylabel("")
        ax.set_xticks([])
        ax.tick_params(axis="both", which="both", labelsize=16)

        # set the y axis to log scale with the same range in all subplots, showing only powers of 10
        ax.set_yscale("log")
        ax.set_ylim(1e-3, 1e7)
        ax.yaxis.set_major_locator(ticker.LogLocator(base=10, numticks=20))
        ax.yaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
        ax.yaxis.set_minor_formatter(ticker.NullFormatter())

    # hide unused subplots if the grid is larger than the number of datasets
    for ax in axes[len(datasets_order):]:
        ax.set_visible(False)

    # set shared axes labels
    y_label = fig.supylabel("Time (s)", fontsize=18)

    # create a single, shared legend above all subplots
    legend_rows = [
        [label for label, method, _, _ in CONFIGS if method == "mc"],
        [label for label, method, k, l in CONFIGS if method == "ew" and l == 1],
        [label for label, method, k, l in CONFIGS if method == "ew" and k == 100 and l != 1],
    ]
    legend_rows = [row for row in legend_rows if row]
    n_legend_cols = max(len(row) for row in legend_rows)
    handles = []
    for j in range(n_legend_cols):
        for row in legend_rows:
            if j < len(row):
                handles.append(Patch(facecolor=config_palette[row[j]], label=sc(row[j])))
            else:
                handles.append(Patch(visible=False, label=""))
    legend = fig.legend(
        handles=handles,
        title="Method",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=n_legend_cols,
        frameon=False,
        title_fontsize=18,
        fontsize=16
    )

    # add the title of the figure, if any
    extra_artists = [legend, y_label]
    if title is not None:
        extra_artists.append(add_title(fig, title, legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def errors_k_l_plot(plot_df, centrality, palette, n_threads, c, delta, methods_order, datasets_order, output_path, k_values=(20, 50, 100), l_values=(20, 50, 100), n_cols=3, title=None):
    """
    Creates a single figure with one box subplot for each dataset showing the errors across different values of k
    (x axis). Colors encode the methods and, for the approximate methods, different luminances of the same color encode
    the different values of l. The exact method does not depend on l, so it has a single box for each value of k.
    """

    # filter the dataframe by keeping only required data
    df = plot_df[
        (plot_df["Centrality"] == centrality) &
        (plot_df["n_threads"] == n_threads) &
        (plot_df["k"].isin(k_values))
    ]
    ew_mask = (df["Method"] == "ew") & (df["l"].isin(l_values))
    if centrality == "lin":
        ew_mask &= df["c"] == c
    pps_mask = (df["Method"] == "pps") & (df["l"].isin(l_values)) & (df["delta"] == delta)
    df = df[(df["Method"] == "mc") | ew_mask | pps_mask][["Dataset", "Method", "k", "l", "MAE"]].copy()

    # map the names of the methods
    prefix = "Lin" if centrality == "lin" else "Harm"
    df["Method"] = df["Method"].map({"mc": "MC-Exact", "ew": f"{framework}-{prefix}EW", "pps": f"{framework}-{prefix}PPS"})
    df["k"] = df["k"].astype(int)
    k_order = [k for k in sorted(k_values) if k in set(df["k"])]

    # create a label for each combination of method and l (a single one for the exact method)
    def config_label(method, l):
        return method if method == "MC-Exact" else rf"{method} ($\ell={int(l)}$)"
    df["Config"] = [config_label(m, l) for m, l in zip(df["Method"], df["l"])]

    # order of the boxes and colors: the color of the method, with increasing luminance for increasing values of l
    configs_order = []
    config_palette = {}
    legend_rows = []
    for method in methods_order:
        if method == "MC-Exact":
            configs_order.append(method)
            config_palette[method] = palette[method]
            legend_rows.append([method])
        else:
            shades = sns.light_palette(palette[method], n_colors=len(l_values) + 1)[1:]
            row = []
            for l, shade in zip(sorted(l_values), shades):
                label = config_label(method, l)
                configs_order.append(label)
                config_palette[label] = shade
                row.append(label)
            legend_rows.append(row)

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # compute the number of rows for the subplots
    n_rows = int(np.ceil(len(datasets_order) / n_cols))

    # initialize the figure with the desired number of rows and columns
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 4 * n_rows), squeeze=False, layout="constrained")

    # add some space among rows
    fig.get_layout_engine().set(hspace=0.06)

    # flatten the array with the axes of the subplots
    axes = axes.flatten()

    # iterate over the subplots and datasets
    for i, (ax, dataset) in enumerate(zip(axes, datasets_order)):

        # extract the current dataset
        dataset_df = df[df["Dataset"] == dataset]

        # create the barplot: one group of bars per value of k, one bar per method and value of l
        sns.barplot(
            data=dataset_df,
            x="k",
            y="MAE",
            hue="Config",
            order=k_order,
            hue_order=configs_order,
            palette=config_palette,
            errorbar="sd",
            err_kws={"linewidth": 1},
            ax=ax,
            saturation=1
        )

        # remove the legend: we want a single legend for all subplots on top of them
        if ax.get_legend() is not None:
            ax.get_legend().remove()

        # set title, axes labels and ticks
        ax.set_title(bold(dataset), fontsize=18, fontweight="bold")
        ax.set_xlabel(f"({chr(ord('a') + i)})", fontsize=18)
        ax.set_ylabel("")
        ax.tick_params(axis="both", which="both", labelsize=16)

        # make the y axis start from 0, with a tick every 0.002 (so that the 3-decimal labels are exact)
        if centrality == "harmonic":
            ax.set_ylim(0, 0.016)
            ax.yaxis.set_major_locator(ticker.MultipleLocator(0.002))
        else:
            ax.set_ylim(0, 0.024)
            ax.yaxis.set_major_locator(ticker.MultipleLocator(0.003))
        ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))

        # show the values of the y axis only in the first subplot of each row (all subplots share the same range)
        if i % n_cols != 0:
            ax.tick_params(axis="y", labelleft=False)

    # hide unused subplots if the grid is larger than the number of datasets
    for ax in axes[len(datasets_order):]:
        ax.set_visible(False)

    # set shared axes labels
    x_label = fig.supxlabel(r"Number of Sampled Possible Worlds $k$", fontsize=18)
    y_label = fig.supylabel("Error (MAE)", fontsize=18)

    # create a single, shared legend above all subplots, with one row per method and one column per value of l:
    # matplotlib fills legends column by column, so the handles are listed column by column, padding the shorter rows
    n_legend_cols = max(len(row) for row in legend_rows)
    handles = []
    for j in range(n_legend_cols):
        for row in legend_rows:
            if j < len(row):
                handles.append(Patch(facecolor=config_palette[row[j]], label=sc(row[j])))
            else:
                handles.append(Patch(visible=False, label=""))
    legend = fig.legend(
        handles=handles,
        title="Method",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=n_legend_cols,
        frameon=False,
        title_fontsize=18,
        fontsize=16
    )

    # add the title of the figure, if any
    extra_artists = [legend, x_label, y_label]
    if title is not None:
        extra_artists.append(add_title(fig, title, legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def errors_configs_plot(plot_df, colors, n_threads, datasets_order, output_path, n_cols=3, title=None):
    """
    Creates a single figure with one box subplot for each dataset comparing the errors (harmonic centrality) of:
    MC with k = 100, HarmonicEW with k = 10000 and l = 1, and HarmonicEW with k = 100 and l = 20, 50, 100.
    """

    # labels of the configurations, in the order they appear in the plot
    configs_order = [label for label, _, _, _ in CONFIGS]

    # colors of the configurations
    config_palette = configs_palette(colors)

    # filter the dataframe by keeping only required data
    df = plot_df[(plot_df["Centrality"] == "harmonic") & (plot_df["n_threads"] == n_threads)]
    config_dfs = []
    for label, method, k, l in CONFIGS:
        mask = (df["Method"] == method) & (df["k"] == k)
        if l is not None:
            mask &= df["l"] == l
        config_df = df[mask][["Dataset", "MAE"]].copy()
        config_df["Config"] = label
        config_dfs.append(config_df)
    df = pd.concat(config_dfs, ignore_index=True)

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # compute the number of rows for the subplots
    n_rows = int(np.ceil(len(datasets_order) / n_cols))

    # initialize the figure with the desired number of rows and columns
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 4 * n_rows), squeeze=False, layout="constrained")

    # add some space among rows
    fig.get_layout_engine().set(hspace=0.06)

    # flatten the array with the axes of the subplots
    axes = axes.flatten()

    # iterate over the subplots and datasets
    for i, (ax, dataset) in enumerate(zip(axes, datasets_order)):

        # extract the current dataset
        dataset_df = df[df["Dataset"] == dataset]

        # create the boxplot: one box per configuration
        sns.barplot(
            data=dataset_df,
            x="Config",
            y="MAE",
            hue="Config",
            order=configs_order,
            hue_order=configs_order,
            palette=config_palette,
            errorbar="sd",
            err_kws={"linewidth": 1},
            dodge=False,
            ax=ax,
            saturation=1
        )

        # remove the legend: we want a single legend for all subplots on top of them
        if ax.get_legend() is not None:
            ax.get_legend().remove()

        # set title, axes labels and ticks (the configurations are identified by the legend, not by the x ticks)
        ax.set_title(bold(dataset), fontsize=18, fontweight="bold")
        ax.set_xlabel(f"({chr(ord('a') + i)})", fontsize=18)
        ax.set_ylabel("")
        ax.set_xticks([])
        ax.tick_params(axis="both", which="both", labelsize=16)

        # make the y axis start from 0 and format its values to 3 decimals
        ax.set_ylim(0, 0.016)
        ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))

    # hide unused subplots if the grid is larger than the number of datasets
    for ax in axes[len(datasets_order):]:
        ax.set_visible(False)

    # set shared axes labels
    y_label = fig.supylabel("Error (MAE)", fontsize=18)

    # create a single, shared legend above all subplots
    legend_rows = [
        [label for label, method, _, _ in CONFIGS if method == "mc"],
        [label for label, method, k, l in CONFIGS if method == "ew" and l == 1],
        [label for label, method, k, l in CONFIGS if method == "ew" and k == 100 and l != 1],
    ]
    legend_rows = [row for row in legend_rows if row]
    n_legend_cols = max(len(row) for row in legend_rows)
    handles = []
    for j in range(n_legend_cols):
        for row in legend_rows:
            if j < len(row):
                handles.append(Patch(facecolor=config_palette[row[j]], label=sc(row[j])))
            else:
                handles.append(Patch(visible=False, label=""))
    legend = fig.legend(
        handles=handles,
        title="Method",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=n_legend_cols,
        frameon=False,
        title_fontsize=18,
        fontsize=16
    )

    # add the title of the figure, if any
    extra_artists = [legend, y_label]
    if title is not None:
        extra_artists.append(add_title(fig, title, legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def times_errors_c_plot(plot_df, palette, n_threads, k, l, datasets_order, output_path, title=None):
    """
    Creates a single figure showing the errors (top row, boxes) and the running times (bottom row, bars) of LinEW
    across different values of c, with k and l fixed. Each column corresponds to a dataset.
    """

    # filter the dataframe by keeping only required data
    df = plot_df[
        (plot_df["Centrality"] == "lin") &
        (plot_df["Method"] == "ew") &
        (plot_df["n_threads"] == n_threads) &
        (plot_df["k"] == k) &
        (plot_df["l"] == l)
    ][["Dataset", "c", "Time", "MAE"]].copy()
    df["c"] = df["c"].astype(int)
    c_order = sorted(df["c"].unique())

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # initialize the figure: two rows (errors, times) and one column per dataset, with the same total width
    # as the other grid plots, so that the fonts have the same size once the figure is scaled to \textwidth
    n_cols = len(datasets_order)
    fig, axes = plt.subplots(2, n_cols, figsize=(15, 7), squeeze=False, layout="constrained")

    # add some space among rows
    fig.get_layout_engine().set(hspace=0.06)

    # iterate over the datasets (columns)
    for j, dataset in enumerate(datasets_order):

        # extract the current dataset
        dataset_df = df[df["Dataset"] == dataset]

        # bottom row: barplot of the running times, one bar per value of c, all with the color of LinEW
        ax_time = axes[1, j]
        sns.barplot(
            data=dataset_df,
            x="c",
            y="Time",
            errorbar="sd",
            order=c_order,
            color=palette[f"{framework}-LinEW"],
            ax=ax_time,
            saturation=1
        )

        # top row: boxplot of the errors, one box per value of c, all with the color of LinEW
        ax_error = axes[0, j]
        sns.barplot(
            data=dataset_df,
            x="c",
            y="MAE",
            order=c_order,
            errorbar="sd",
            err_kws={"linewidth": 1},
            color=palette[f"{framework}-LinEW"],
            ax=ax_error,
            saturation=1
        )

        # set the title (dataset name) only on the top row
        ax_error.set_title(bold(dataset), fontsize=18, fontweight="bold")

        # set the labels "(a)", "(b)", ... below each subplot, row by row, and the size of the ticks
        for row, ax in enumerate([ax_error, ax_time]):
            ax.set_xlabel(f"({chr(ord('a') + row * n_cols + j)})", fontsize=18)
            ax.set_ylabel("")
            ax.tick_params(axis="both", which="both", labelsize=16)

        # set the y axis of the times to log scale with the same range in all subplots, showing only powers of 10
        ax_time.set_yscale("log")
        ax_time.set_ylim(1e-2, 1e5)
        ax_time.yaxis.set_major_locator(ticker.LogLocator(base=10, numticks=20))
        ax_time.yaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
        ax_time.yaxis.set_minor_formatter(ticker.NullFormatter())

        # make the y axis of the errors start from 0, with a tick every 0.001 (so that the 3-decimal labels are exact)
        ax_error.set_ylim(0, 0.005)
        ax_error.yaxis.set_major_locator(ticker.MultipleLocator(0.001))
        ax_error.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))

        # show the values of the y axis only in the first column (all subplots of a row share the same range)
        if j > 0:
            ax_time.tick_params(axis="y", labelleft=False)
            ax_error.tick_params(axis="y", labelleft=False)

    # set the labels of the y axes on the first column, one per row
    axes[0, 0].set_ylabel("Error (MAE)", fontsize=18)
    axes[1, 0].set_ylabel("Time (s)", fontsize=18)

    # set the shared label of the x axis
    x_label = fig.supxlabel(r"$c$", fontsize=18)

    # add the title of the figure, if any
    extra_artists = [x_label]
    if title is not None:
        extra_artists.append(add_title(fig, title))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def times_errors_delta_plot(plot_df, centrality, palette, n_threads, k, l, datasets_order, output_path, title=None):
    """
    Creates a single figure showing the errors (top row, boxes) and the running times (bottom row, bars) of the PPS method
    across different values of delta, with k and l fixed. Each column corresponds to a dataset.
    """

    # filter the dataframe by keeping only required data
    df = plot_df[
        (plot_df["Centrality"] == centrality) &
        (plot_df["Method"] == "pps") &
        (plot_df["n_threads"] == n_threads) &
        (plot_df["k"] == k) &
        (plot_df["l"] == l)
    ][["Dataset", "delta", "Time", "MAE"]].copy()

    # use the values of delta as compact labels (e.g. 0.01 instead of 0.010000), sorted by value
    delta_values = sorted(df["delta"].unique())
    df["delta"] = df["delta"].map(lambda d: f"{d:g}")
    delta_order = [f"{d:g}" for d in delta_values]

    # color of the PPS method for the current centrality
    pps_color = palette[f"{framework}-LinPPS" if centrality == "lin" else f"{framework}-HarmPPS"]

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # initialize the figure: two rows (errors, times) and one column per dataset, with the same total width
    # as the other grid plots, so that the fonts have the same size once the figure is scaled to \textwidth
    n_cols = len(datasets_order)
    fig, axes = plt.subplots(2, n_cols, figsize=(15, 7), squeeze=False, layout="constrained")

    # add some space among rows
    fig.get_layout_engine().set(hspace=0.06)

    # iterate over the datasets (columns)
    for j, dataset in enumerate(datasets_order):

        # extract the current dataset
        dataset_df = df[df["Dataset"] == dataset]

        # top row: boxplot of the errors, one box per value of delta, all with the color of the PPS method
        ax_error = axes[0, j]
        sns.barplot(
            data=dataset_df,
            x="delta",
            y="MAE",
            order=delta_order,
            errorbar="sd",
            err_kws={"linewidth": 1},
            color=pps_color,
            ax=ax_error,
            saturation=1
        )

        # bottom row: barplot of the running times, one bar per value of delta, all with the color of the PPS method
        ax_time = axes[1, j]
        sns.barplot(
            data=dataset_df,
            x="delta",
            y="Time",
            errorbar="sd",
            order=delta_order,
            color=pps_color,
            ax=ax_time,
            saturation=1
        )

        # set the title (dataset name) only on the top row
        ax_error.set_title(bold(dataset), fontsize=18, fontweight="bold")

        # set the labels "(a)", "(b)", ... below each subplot, row by row, and the size of the ticks
        for row, ax in enumerate([ax_error, ax_time]):
            ax.set_xlabel(f"({chr(ord('a') + row * n_cols + j)})", fontsize=18)
            ax.set_ylabel("")
            ax.tick_params(axis="both", which="both", labelsize=16)

            # smaller labels for the values of delta, otherwise they overlap in the narrow subplots
            ax.tick_params(axis="x", which="both", labelsize=13)

        # make the y axis of the errors start from 0, with a tick every 0.001 (so that the 3-decimal labels are exact)
        ax_error.set_ylim(0, 0.005)
        ax_error.yaxis.set_major_locator(ticker.MultipleLocator(0.001))
        ax_error.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))

        # set the y axis of the times to log scale with the same range in all subplots, showing only powers of 10
        ax_time.set_yscale("log")
        ax_time.set_ylim(1e-2, 1e5)
        ax_time.yaxis.set_major_locator(ticker.LogLocator(base=10, numticks=20))
        ax_time.yaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
        ax_time.yaxis.set_minor_formatter(ticker.NullFormatter())

        # show the values of the y axis only in the first column (all subplots of a row share the same range)
        if j > 0:
            ax_error.tick_params(axis="y", labelleft=False)
            ax_time.tick_params(axis="y", labelleft=False)

    # set the labels of the y axes on the first column, one per row
    axes[0, 0].set_ylabel("Error (MAE)", fontsize=18)
    axes[1, 0].set_ylabel("Time (s)", fontsize=18)

    # set the shared label of the x axis
    x_label = fig.supxlabel(r"$\delta$", fontsize=18)

    # add the title of the figure, if any
    extra_artists = [x_label]
    if title is not None:
        extra_artists.append(add_title(fig, title))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def time_error_plots(lin_plot_df, harmonic_plot_df, palette, markers, methods_order_lin, methods_order_harmonic, datasets_order, output_path, title=None):
    """
    Creates a single figure with a subplot per centrality showing error and time across datasets.
    """

    # close previous plots
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # create the figure
    fig, axes = plt.subplots(1, 2, figsize=(14, 5), layout="constrained")

    # data, title and minimum value of the x axis for each subplot
    subplots = [
        (harmonic_plot_df, "Harmonic Centrality", 1e-2),
        (lin_plot_df, "Lin's Index", 1e-1),
    ]

    # iterate over the subplots
    for i, (ax, (plot_df, subplot_title, x_min)) in enumerate(zip(axes, subplots)):

        # iterate through the rows of the input df
        for _, row in plot_df.iterrows():

            # extract mean and std of times and errors
            t, t_std = row["Time"], row["Time_std"]
            e, e_std = row["MAE"], row["MAE_std"]

            # clip the lower bars: time must stay > 0 on a log axis, MAE can't be < 0
            x_lower = min(t_std, t * 0.999)
            y_lower = min(e_std, e)

            # points: semi-transparent fill
            ax.plot(
                t, e,
                marker=markers[row["Dataset"]], linestyle="none",
                markerfacecolor=to_rgba(palette[row["Method"]], 0.5),
                markeredgecolor=palette[row["Method"]],
                markersize=12 if markers[row["Dataset"]] != "*" else 12 * 1.3,
                markeredgewidth=0,
                zorder=2,
            )

            # error bars on top of the points
            ax.errorbar(
                t, e,
                xerr=[[x_lower], [t_std]],
                yerr=[[y_lower], [e_std]],
                fmt="none",
                ecolor=palette[row["Method"]],
                elinewidth=1, capsize=3,
                zorder=3,
            )

        # set title and label of the subplot
        ax.set_title(bold(subplot_title), fontsize=16, fontweight="bold")
        ax.set_xlabel(f"({chr(ord('a') + i)})", fontsize=16)
        ax.set_ylabel("")
        ax.tick_params(axis="both", which="both", labelsize=14)

        # show only powers of 10 in the x axis and make it start from the desired value based on the centrality
        ax.set_xscale("log")
        ax.set_xlim(1e-2, 1e7)
        ax.xaxis.set_major_locator(ticker.LogLocator(base=10, numticks=20))
        ax.xaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
        ax.xaxis.set_minor_formatter(ticker.NullFormatter())

        # format the values in the y axis to 3 decimals and make it start from 0
        ax.set_ylim(0, 0.005)
        ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))
        ax.yaxis.set_major_locator(ticker.MultipleLocator(0.001))

    # set shared axes labels
    x_label = fig.supxlabel("Time (s)", fontsize=16)
    y_label = fig.supylabel("Error (MAE)", fontsize=16)
    
    # create a shared legend with datasets above the subplots
    dataset_handles = [Line2D([], [], marker=markers[d], linestyle="none", color="lightgray", label=d, markersize=12 if markers[d] != "*" else 12 * 1.3, markeredgewidth=0.5) for d in datasets_order]
    dataset_legend = fig.legend(
        handles=dataset_handles, title="Dataset",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=len(datasets_order),
        frameon=False,
        title_fontsize=16,
        fontsize=14
    )

    # create a shared legend with methods above the legend with datasets: its position is computed from
    # the top of the legend with datasets, which is known only after drawing the figure
    # create a shared legend with methods above the subplots
    method_labels = [m if m_lin == m_harmonic else f"{m_lin} / {m_harmonic}" for m, m_lin, m_harmonic in zip(methods_order_lin, methods_order_lin, methods_order_harmonic)]
    method_handles = [Line2D([], [], marker="o", linestyle="none", color=palette[m], label=sc(label), markersize=12, markeredgewidth=0) for m, label in zip(methods_order_lin, method_labels)]
    fig.canvas.draw()
    dataset_legend_top = dataset_legend.get_window_extent().transformed(fig.transFigure.inverted()).y1
    method_legend = fig.legend(
        handles=method_handles, title="Method",
        loc="lower center", bbox_to_anchor=(0.5, dataset_legend_top + 0.02), ncol=len(method_handles), frameon=False,
        title_fontsize=16,
        fontsize=14
    )

    # add the title of the figure, if any (above the legend with methods)
    extra_artists = [method_legend, dataset_legend, x_label, y_label]
    if title is not None:
        extra_artists.append(add_title(fig, title, method_legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def times_errors_k_l_plot(plot_df, centrality, palette, n_threads, c, delta, methods_order, datasets_order, output_path, k_values=(20, 50, 100), l_values=(20, 50, 100), n_cols=3, title=None, height=12):
    """
    Creates a single figure with the errors (top block, labeled (a)) and the running times (bottom block, labeled (b))
    across different values of k (x axis), with one subplot per dataset in each block. Colors encode the methods and,
    for the approximate methods, different luminances of the same color encode the different values of l. The exact
    method does not depend on l, so it has a single bar for each value of k. The legend and the title are shared.
    """

    # filter the dataframe by keeping only required data
    df = plot_df[
        (plot_df["Centrality"] == centrality) &
        (plot_df["n_threads"] == n_threads) &
        (plot_df["k"].isin(k_values))
    ]
    ew_mask = (df["Method"] == "ew") & (df["l"].isin(l_values))
    if centrality == "lin":
        ew_mask &= df["c"] == c
    pps_mask = (df["Method"] == "pps") & (df["l"].isin(l_values)) & (df["delta"] == delta)
    df = df[(df["Method"] == "mc") | ew_mask | pps_mask][["Dataset", "Method", "k", "l", "Time", "MAE"]].copy()

    # map the names of the methods
    prefix = "Lin" if centrality == "lin" else "Harm"
    df["Method"] = df["Method"].map({"mc": "MC-Exact", "ew": f"{framework}-{prefix}EW", "pps": f"{framework}-{prefix}PPS"})
    df["k"] = df["k"].astype(int)
    k_order = [k for k in sorted(k_values) if k in set(df["k"])]

    # create a label for each combination of method and l (a single one for the exact method)
    def config_label(method, l):
        return method if method == "MC-Exact" else rf"{method} ($\ell={int(l)}$)"
    df["Config"] = [config_label(m, l) for m, l in zip(df["Method"], df["l"])]

    # order of the bars and colors: the color of the method, with increasing luminance for increasing values of l
    configs_order = []
    config_palette = {}
    legend_rows = []
    for method in methods_order:
        if method == "MC-Exact":
            configs_order.append(method)
            config_palette[method] = palette[method]
            legend_rows.append([method])
        else:
            shades = sns.light_palette(palette[method], n_colors=len(l_values) + 1)[1:]
            row = []
            for l, shade in zip(sorted(l_values), shades):
                label = config_label(method, l)
                configs_order.append(label)
                config_palette[label] = shade
                row.append(label)
            legend_rows.append(row)

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # compute the number of rows of subplots in each block
    n_rows = int(np.ceil(len(datasets_order) / n_cols))

    # initialize the figure with two blocks (subfigures), one above the other: errors on top, times below
    # (the width sets the size of the fonts once the figure is scaled to \textwidth, the height only the height of the subplots)
    fig = plt.figure(figsize=(5 * n_cols, height), layout="constrained")
    subfig_errors, subfig_times = fig.subfigures(2, 1, hspace=0.03)

    # little space among the rows of subplots and among the blocks, to make the figure compact
    fig.get_layout_engine().set(hspace=0.02, h_pad=0.02)

    # labels of the blocks and of their axes, which must be passed to savefig, otherwise they get cropped
    extra_artists = []

    # (subfigure, measured value, label of the y axis, label below the block) for each block
    blocks = [
        (subfig_errors, "MAE", "Error (MAE)", "(a)"),
        (subfig_times, "Time", "Time (s)", "(b)"),
    ]

    # iterate over the blocks
    for subfig, y, y_label_text, block_label in blocks:

        # initialize the subplots of the block
        axes = subfig.subplots(n_rows, n_cols, squeeze=False)
        axes = axes.flatten()

        # iterate over the subplots and datasets
        for i, (ax, dataset) in enumerate(zip(axes, datasets_order)):

            # extract the current dataset
            dataset_df = df[df["Dataset"] == dataset]

            # create the barplot: one group of bars per value of k, one bar per method and value of l
            sns.barplot(
                data=dataset_df,
                x="k",
                y=y,
                hue="Config",
                order=k_order,
                hue_order=configs_order,
                palette=config_palette,
                errorbar="sd",
                err_kws={"linewidth": 1},
                ax=ax,
                saturation=1
            )

            # remove the legend: we want a single legend for the whole figure
            if ax.get_legend() is not None:
                ax.get_legend().remove()

            # set title, axes labels and ticks
            ax.set_title(bold(dataset), fontsize=18, fontweight="bold")
            ax.set_xlabel("")
            ax.set_ylabel("")
            ax.tick_params(axis="both", which="both", labelsize=16)

            # set the range and the format of the y axis
            if y == "MAE":
                # make the y axis start from 0, with few ticks (the subplots are short) and exact 3-decimal labels
                if centrality == "harmonic":
                    ax.set_ylim(0, 0.012)
                    ax.yaxis.set_major_locator(ticker.MultipleLocator(0.002))
                else:
                    ax.set_ylim(0, 0.020)
                    ax.yaxis.set_major_locator(ticker.MultipleLocator(0.004))
                ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))
            else:
                # log scale with the same range in all subplots, labeling every other power of 10 (the subplots are short)
                ax.set_yscale("log")
                ax.set_ylim(1e-3, 1e8)
                ax.yaxis.set_major_locator(ticker.FixedLocator([1e-2, 1e0, 1e2, 1e4, 1e6, 1e8]))
                ax.yaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
                ax.yaxis.set_minor_formatter(ticker.NullFormatter())

            # show the values of the y axis only in the first subplot of each row (all subplots share the same range)
            if i % n_cols != 0:
                ax.tick_params(axis="y", labelleft=False)

            # show the values of k only in the last row of the block (all subplots share the same values)
            if i < (n_rows - 1) * n_cols:
                ax.tick_params(axis="x", labelbottom=False)

        # hide unused subplots if the grid is larger than the number of datasets
        for ax in axes[len(datasets_order):]:
            ax.set_visible(False)

        # label of the x axis under the central subplot of the last row, and label of the block below it
        axes[(n_rows - 1) * n_cols + n_cols // 2].set_xlabel(r"Number of Sampled Possible Worlds $k$", fontsize=18)
        extra_artists.append(subfig.supxlabel(bold(block_label), fontsize=18, fontweight="bold"))

        # label of the y axis of the block
        extra_artists.append(subfig.supylabel(y_label_text, fontsize=18))

    # create a single, shared legend above the whole figure, with one row per method and one column per value of l:
    # matplotlib fills legends column by column, so the handles are listed column by column, padding the shorter rows
    n_legend_cols = max(len(row) for row in legend_rows)
    handles = []
    for j in range(n_legend_cols):
        for row in legend_rows:
            if j < len(row):
                handles.append(Patch(facecolor=config_palette[row[j]], label=sc(row[j])))
            else:
                handles.append(Patch(visible=False, label=""))
    legend = fig.legend(
        handles=handles,
        title="Method",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=n_legend_cols,
        frameon=False,
        title_fontsize=18,
        fontsize=16
    )

    # add the title of the figure, if any
    extra_artists.append(legend)
    if title is not None:
        extra_artists.append(add_title(fig, title, legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def times_errors_configs_plot(plot_df, colors, n_threads, datasets_order, output_path, n_cols=3, title=None, height=11):
    """
    Creates a single figure with the errors (top block, labeled (a)) and the running times (bottom block, labeled (b))
    of the configurations in CONFIGS (harmonic centrality), with one subplot per dataset in each block. The legend and
    the title are shared.
    """

    # labels of the configurations, in the order they appear in the plot
    configs_order = [label for label, _, _, _ in CONFIGS]

    # colors of the configurations
    config_palette = configs_palette(colors)

    # filter the dataframe by keeping only required data
    df = plot_df[(plot_df["Centrality"] == "harmonic") & (plot_df["n_threads"] == n_threads)]
    config_dfs = []
    for label, method, k, l in CONFIGS:
        mask = (df["Method"] == method) & (df["k"] == k)
        if l is not None:
            mask &= df["l"] == l
        config_df = df[mask][["Dataset", "Time", "MAE"]].copy()
        config_df["Config"] = label
        config_dfs.append(config_df)
    df = pd.concat(config_dfs, ignore_index=True)

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # compute the number of rows of subplots in each block
    n_rows = int(np.ceil(len(datasets_order) / n_cols))

    # initialize the figure with two blocks (subfigures), one above the other: errors on top, times below
    # (the width sets the size of the fonts once the figure is scaled to \textwidth, the height only the height of the subplots)
    fig = plt.figure(figsize=(5 * n_cols, height), layout="constrained")
    subfig_errors, subfig_times = fig.subfigures(2, 1, hspace=0.03)

    # little space among the rows of subplots, to make the figure compact
    fig.get_layout_engine().set(hspace=0.02, h_pad=0.02)

    # labels of the blocks and of their axes, which must be passed to savefig, otherwise they get cropped
    extra_artists = []

    # (subfigure, measured value, label of the y axis, label below the block) for each block
    blocks = [
        (subfig_errors, "MAE", "Error (MAE)", "(a)"),
        (subfig_times, "Time", "Time (s)", "(b)"),
    ]

    # iterate over the blocks
    for subfig, y, y_label_text, block_label in blocks:

        # initialize the subplots of the block
        axes = subfig.subplots(n_rows, n_cols, squeeze=False)
        axes = axes.flatten()

        # iterate over the subplots and datasets
        for i, (ax, dataset) in enumerate(zip(axes, datasets_order)):

            # extract the current dataset
            dataset_df = df[df["Dataset"] == dataset]

            # create the barplot: one bar per configuration
            sns.barplot(
                data=dataset_df,
                x="Config",
                y=y,
                hue="Config",
                order=configs_order,
                hue_order=configs_order,
                palette=config_palette,
                errorbar="sd",
                err_kws={"linewidth": 1},
                dodge=False,
                ax=ax,
                saturation=1
            )

            # remove the legend: we want a single legend for the whole figure
            if ax.get_legend() is not None:
                ax.get_legend().remove()

            # set title, axes labels and ticks (the configurations are identified by the legend, not by the x ticks)
            ax.set_title(bold(dataset), fontsize=18, fontweight="bold")
            ax.set_xlabel("")
            ax.set_ylabel("")
            ax.set_xticks([])
            ax.tick_params(axis="both", which="both", labelsize=16)

            # set the range and the format of the y axis
            if y == "MAE":
                # make the y axis start from 0, with few ticks (the subplots are short) and exact 3-decimal labels
                ax.set_ylim(0, 0.016)
                ax.yaxis.set_major_locator(ticker.MultipleLocator(0.004))
                ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))
            else:
                # log scale with the same range in all subplots, labeling every other power of 10 (the subplots are short)
                ax.set_yscale("log")
                ax.set_ylim(1e-3, 1e8)
                ax.yaxis.set_major_locator(ticker.FixedLocator([1e-2, 1e0, 1e2, 1e4, 1e6, 1e8]))
                ax.yaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
                ax.yaxis.set_minor_formatter(ticker.NullFormatter())

            # show the values of the y axis only in the first subplot of each row (all subplots share the same range)
            if i % n_cols != 0:
                ax.tick_params(axis="y", labelleft=False)

        # hide unused subplots if the grid is larger than the number of datasets
        for ax in axes[len(datasets_order):]:
            ax.set_visible(False)

        # label of the block below it and label of its y axis
        extra_artists.append(subfig.supxlabel(bold(block_label), fontsize=18, fontweight="bold"))
        extra_artists.append(subfig.supylabel(y_label_text, fontsize=18))

    # create a single, shared legend above the whole figure, with one row per group of configurations (MC, EW with
    # l = 1 and increasing k, EW with k = 100 and increasing l): matplotlib fills legends column by column, so the
    # handles are listed column by column, padding the shorter rows
    legend_rows = [
        [label for label, method, _, _ in CONFIGS if method == "mc"],
        [label for label, method, k, l in CONFIGS if method == "ew" and l == 1],
        [label for label, method, k, l in CONFIGS if method == "ew" and k == 100 and l != 1],
    ]
    legend_rows = [row for row in legend_rows if row]
    n_legend_cols = max(len(row) for row in legend_rows)
    handles = []
    for j in range(n_legend_cols):
        for row in legend_rows:
            if j < len(row):
                handles.append(Patch(facecolor=config_palette[row[j]], label=sc(row[j])))
            else:
                handles.append(Patch(visible=False, label=""))
    legend = fig.legend(
        handles=handles,
        title="Method",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=n_legend_cols,
        frameon=False,
        title_fontsize=18,
        fontsize=16
    )

    # add the title of the figure, if any
    extra_artists.append(legend)
    if title is not None:
        extra_artists.append(add_title(fig, title, legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def times_errors_delta_plots(plot_df, palette, n_threads, k, l, datasets_order, output_path, title=None, height=11):
    """
    Creates a single figure with two blocks, one above the other: harmonic centrality (top, labeled (a)) and Lin's index
    (bottom, labeled (b)). Each block shows the errors (first row) and the running times (second row) of the PPS method
    across different values of delta, with k and l fixed, with one column per dataset. The legend and the title are shared.
    """

    # filter the dataframe by keeping only required data (both centralities)
    df = plot_df[
        (plot_df["Method"] == "pps") &
        (plot_df["n_threads"] == n_threads) &
        (plot_df["k"] == k) &
        (plot_df["l"] == l)
    ][["Centrality", "Dataset", "delta", "Time", "MAE"]].copy()

    # use the values of delta as compact labels (e.g. 0.01 instead of 0.010000), sorted by value
    delta_values = sorted(df["delta"].unique())
    df["delta"] = df["delta"].map(lambda d: f"{d:g}")
    delta_order = [f"{d:g}" for d in delta_values]

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # initialize the figure with two blocks (subfigures), one above the other: harmonic centrality on top, Lin's index below
    # (the width sets the size of the fonts once the figure is scaled to \textwidth, the height only the height of the subplots)
    n_cols = len(datasets_order)
    fig = plt.figure(figsize=(15, height), layout="constrained")
    subfig_harmonic, subfig_lin = fig.subfigures(2, 1, hspace=0.03)

    # little space among the rows of subplots, to make the figure compact
    fig.get_layout_engine().set(hspace=0.02, h_pad=0.02)

    # labels of the blocks and of their axes, which must be passed to savefig, otherwise they get cropped
    extra_artists = []

    # colors of the PPS methods: the PPS color, lighter (blended with white) for the harmonic centrality,
    # darker (blended with black) for Lin's index
    pps_base = to_rgba(palette[f"{framework}-LinPPS"])
    pps_colors = {
        f"{framework}-HarmPPS": sns.light_palette(pps_base, n_colors=3)[1],
        f"{framework}-LinPPS": tuple(0.65 * channel for channel in pps_base[:3]),
    }

    # (subfigure, centrality, PPS method, label below the block) for each block
    blocks = [
        (subfig_harmonic, "harmonic", f"{framework}-HarmPPS", "(a)"),
        (subfig_lin, "lin", f"{framework}-LinPPS", "(b)"),
    ]

    # iterate over the blocks
    for subfig, centrality, method, block_label in blocks:

        # color of the PPS method of the current centrality
        pps_color = pps_colors[method]

        # nested subfigure holding the subplots, so that the label of the x axis (delta) can be placed below them
        # and the label of the block below the label of the x axis
        inner = subfig.subfigures(1, 1)
        axes = inner.subplots(2, n_cols, squeeze=False)

        # extract the data of the current centrality
        centrality_df = df[df["Centrality"] == centrality]

        # iterate over the datasets (columns)
        for j, dataset in enumerate(datasets_order):

            # extract the current dataset
            dataset_df = centrality_df[centrality_df["Dataset"] == dataset]

            # first row: barplot of the errors, one bar per value of delta, all with the color of the PPS method
            ax_error = axes[0, j]
            sns.barplot(
                data=dataset_df,
                x="delta",
                y="MAE",
                order=delta_order,
                errorbar="sd",
                err_kws={"linewidth": 1},
                color=pps_color,
                ax=ax_error,
                saturation=1
            )

            # second row: barplot of the running times, one bar per value of delta, all with the color of the PPS method
            ax_time = axes[1, j]
            sns.barplot(
                data=dataset_df,
                x="delta",
                y="Time",
                errorbar="sd",
                err_kws={"linewidth": 1},
                order=delta_order,
                color=pps_color,
                ax=ax_time,
                saturation=1
            )

            # set the title (dataset name) only on the first row of the block
            ax_error.set_title(bold(dataset), fontsize=18, fontweight="bold")

            # remove the labels of the axes and set the size of the ticks
            for ax in [ax_error, ax_time]:
                ax.set_xlabel("")
                ax.set_ylabel("")
                ax.tick_params(axis="both", which="both", labelsize=16)

                # smaller labels for the values of delta, otherwise they overlap in the narrow subplots
                ax.tick_params(axis="x", which="both", labelsize=13)

            # show the values of delta only in the second row (both rows share the same values)
            ax_error.tick_params(axis="x", labelbottom=False)

            # make the y axis of the errors start from 0, with few ticks (the subplots are short) and exact 3-decimal labels
            ax_error.set_ylim(0, 0.005)
            ax_error.yaxis.set_major_locator(ticker.MultipleLocator(0.001))
            ax_error.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))

            # set the y axis of the times to log scale with the same range in all subplots, labeling every other power of 10
            ax_time.set_yscale("log")
            ax_time.set_ylim(1e-2, 1e5)
            ax_time.yaxis.set_major_locator(ticker.FixedLocator([1e-2, 1e0, 1e2, 1e4]))
            ax_time.yaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
            ax_time.yaxis.set_minor_formatter(ticker.NullFormatter())

            # show the values of the y axis only in the first column (all subplots of a row share the same range)
            if j > 0:
                ax_error.tick_params(axis="y", labelleft=False)
                ax_time.tick_params(axis="y", labelleft=False)

        # set the labels of the y axes on the first column, one per row
        axes[0, 0].set_ylabel("Error (MAE)", fontsize=18)
        axes[1, 0].set_ylabel("Time (s)", fontsize=18)

        # label of the x axis below the subplots, and label of the block below it
        extra_artists.append(inner.supxlabel(r"$\delta$", fontsize=18))
        extra_artists.append(subfig.supxlabel(bold(block_label), fontsize=18, fontweight="bold"))

    # create a single, shared legend above the whole figure, with the PPS method of each centrality
    handles = [Patch(facecolor=pps_colors[method], label=sc(method)) for _, _, method, _ in blocks]
    legend = fig.legend(
        handles=handles,
        title="Method",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=len(handles),
        frameon=False,
        title_fontsize=18,
        fontsize=16
    )
    extra_artists.append(legend)

    # add the title of the figure, if any
    if title is not None:
        extra_artists.append(add_title(fig, title, legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def sensitivity_plot(plot_df, palette, n_threads, k, l, datasets_order, output_path, title=None, height=15):
    """
    Creates a single figure with three blocks, one below the other: HarmPPS across different values of delta (labeled (a)),
    LinPPS across different values of delta (labeled (b)) and LinEW across different values of c (labeled (c)), with k and
    l fixed. Each block shows the errors (first row) and the running times (second row), with one column per dataset.
    The legend and the title are shared.
    """

    # colors of the methods: the PPS color, lighter (blended with white) for the harmonic centrality and darker
    # (blended with black) for Lin's index, and the EW color for LinEW
    pps_base = to_rgba(palette[f"{framework}-LinPPS"])
    method_colors = {
        f"{framework}-HarmPPS": sns.light_palette(pps_base, n_colors=3)[1],
        f"{framework}-LinPPS": tuple(0.65 * channel for channel in pps_base[:3]),
        f"{framework}-LinEW": palette[f"{framework}-LinEW"],
    }

    # close any previously opened subplot
    plt.close()

    # set theme and style
    sns.set_theme("paper", font_scale=1.0)
    sns.set_style("whitegrid")
    plt.rcParams.update({"text.usetex": USE_LATEX, "font.family": "serif" if USE_LATEX else "sans-serif"})

    # initialize the figure with three blocks (subfigures), one below the other
    # (the width sets the size of the fonts once the figure is scaled to \textwidth, the height only the height of the subplots)
    n_cols = len(datasets_order)
    fig = plt.figure(figsize=(15, height), layout="constrained")
    subfigs = fig.subfigures(3, 1, hspace=0.03)

    # little space among the rows of subplots, to make the figure compact
    fig.get_layout_engine().set(hspace=0.02, h_pad=0.02)

    # labels of the blocks and of their axes, which must be passed to savefig, otherwise they get cropped
    extra_artists = []

    # (subfigure, centrality, method, varying parameter, label of the x axis, name of the method, label below the block)
    blocks = [
        (subfigs[0], "harmonic", "pps", "delta", r"$\delta$", f"{framework}-HarmPPS", "(a)"),
        (subfigs[1], "lin", "pps", "delta", r"$\delta$", f"{framework}-LinPPS", "(b)"),
        (subfigs[2], "lin", "ew", "c", r"$c$", f"{framework}-LinEW", "(c)"),
    ]

    # iterate over the blocks
    for subfig, centrality, method, param, x_label_text, method_name, block_label in blocks:

        # filter the dataframe by keeping only the data of the current block
        df = plot_df[
            (plot_df["Centrality"] == centrality) &
            (plot_df["Method"] == method) &
            (plot_df["n_threads"] == n_threads) &
            (plot_df["k"] == k) &
            (plot_df["l"] == l)
        ][["Dataset", param, "Time", "MAE"]].copy()

        # use the values of the parameter as compact labels (e.g. 0.01 instead of 0.010000, 5 instead of 5.0), sorted by value
        param_values = sorted(df[param].unique())
        df[param] = df[param].map(lambda v: f"{v:g}")
        param_order = [f"{v:g}" for v in param_values]

        # color of the method of the current block
        color = method_colors[method_name]

        # nested subfigure holding the subplots, so that the label of the x axis can be placed below them
        # and the label of the block below the label of the x axis
        inner = subfig.subfigures(1, 1)
        axes = inner.subplots(2, n_cols, squeeze=False)

        # iterate over the datasets (columns)
        for j, dataset in enumerate(datasets_order):

            # extract the current dataset
            dataset_df = df[df["Dataset"] == dataset]

            # first row: barplot of the errors, one bar per value of the parameter
            ax_error = axes[0, j]
            sns.barplot(
                data=dataset_df,
                x=param,
                y="MAE",
                order=param_order,
                errorbar="sd",
                err_kws={"linewidth": 1},
                color=color,
                ax=ax_error,
                saturation=1
            )

            # second row: barplot of the running times, one bar per value of the parameter
            ax_time = axes[1, j]
            sns.barplot(
                data=dataset_df,
                x=param,
                y="Time",
                order=param_order,
                errorbar="sd",
                err_kws={"linewidth": 1},
                color=color,
                ax=ax_time,
                saturation=1
            )

            # set the title (dataset name) only on the first row of the block
            ax_error.set_title(bold(dataset), fontsize=18, fontweight="bold")

            # remove the labels of the axes and set the size of the ticks
            for ax in [ax_error, ax_time]:
                ax.set_xlabel("")
                ax.set_ylabel("")
                ax.tick_params(axis="both", which="both", labelsize=16)

                # smaller labels for the values of delta, otherwise they overlap in the narrow subplots
                if param == "delta":
                    ax.tick_params(axis="x", which="both", labelsize=13)

            # show the values of the parameter only in the second row (both rows share the same values)
            ax_error.tick_params(axis="x", labelbottom=False)

            # make the y axis of the errors start from 0, with a tick every 0.001 (so that the 3-decimal labels are exact)
            ax_error.set_ylim(0, 0.005)
            ax_error.yaxis.set_major_locator(ticker.MultipleLocator(0.001))
            ax_error.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.3f"))

            # set the y axis of the times to log scale with the same range in all subplots, labeling every other power of 10
            ax_time.set_yscale("log")
            ax_time.set_ylim(1e-2, 1e6)
            ax_time.yaxis.set_major_locator(ticker.FixedLocator([1e-2, 1e0, 1e2, 1e4, 1e6]))
            ax_time.yaxis.set_major_formatter(ticker.LogFormatterMathtext(base=10))
            ax_time.yaxis.set_minor_formatter(ticker.NullFormatter())

            # show the values of the y axis only in the first column (all subplots of a row share the same range)
            if j > 0:
                ax_error.tick_params(axis="y", labelleft=False)
                ax_time.tick_params(axis="y", labelleft=False)

        # set the labels of the y axes on the first column, one per row
        axes[0, 0].set_ylabel("Error (MAE)", fontsize=18)
        axes[1, 0].set_ylabel("Time (s)", fontsize=18)

        # label of the x axis below the subplots, and label of the block below it
        extra_artists.append(inner.supxlabel(x_label_text, fontsize=18))
        extra_artists.append(subfig.supxlabel(bold(block_label), fontsize=18, fontweight="bold"))

    # create a single, shared legend above the whole figure, with the method of each block
    handles = [Patch(facecolor=method_colors[method_name], label=sc(method_name)) for *_, method_name, _ in blocks]
    legend = fig.legend(
        handles=handles,
        title="Method",
        loc="lower center",
        bbox_to_anchor=(0.5, 1.0),
        ncol=len(handles),
        frameon=False,
        title_fontsize=18,
        fontsize=16
    )
    extra_artists.append(legend)

    # add the title of the figure, if any
    if title is not None:
        extra_artists.append(add_title(fig, title, legend))

    # save the plot
    plt.savefig(output_path, bbox_inches="tight", bbox_extra_artists=extra_artists)

def parse_args():

    # define the parser
    parser = argparse.ArgumentParser()

    # add the arguments
    parser.add_argument("-i", "--input_dir", required=True, type=str, help="Path to the directory with all produced results for all datasets.")
    parser.add_argument("-o", "--output_dir", required=True, type=str, help="Path to the directory where to store the plots.")

    return parser.parse_args()

if __name__ == "__main__":

    # constants
    n_threads = 16
    k = 100
    l = 100
    c = 5
    delta = 0.01

    # parse command line arguments
    args = parse_args()

    # load the summary results across all experiments into a single dataframe
    summaries_df = pd.concat([pd.read_csv(f, sep="\t") for f in Path(args.input_dir).rglob("summary.tsv")], ignore_index=True, join="outer")

    # map some column names
    summaries_df = summaries_df.rename(
        columns =
            {
                "method": "Method",
                "time": "Time",
                "mae": "MAE",
                "dataset": "Dataset",
                "centrality": "Centrality"
            }
    )

    # map the names of the datasets
    summaries_df["Dataset"] = summaries_df["Dataset"].map(
        {
            "miner": "ChG-Miner",
            "slashdot": "SlashDot",
            "notredame": "Web-NotreDame",
            "google": "Web-Google*",
            "berkstan": "Web-BerkStan*",
            "talk": "Wiki-Talk*"
        }
    )

    # split the df into a df for lin and one for harmonic
    lin_df = summaries_df[summaries_df["Centrality"] == "lin"]
    harmonic_df = summaries_df[summaries_df["Centrality"] == "harmonic"]

    # filter the dataframes to keep only what will be used
    columns_to_keep = ["Method", "Dataset", "exp_rep", "Time", "MAE"]
    lin_df = lin_df[
        (lin_df["n_threads"] == n_threads) &
        (lin_df["k"] == k) & (
            (lin_df["Method"] == "mc") |
            ((lin_df["Method"] == "ew") & (lin_df["l"] == l) & (lin_df["c"] == c)) |
            ((lin_df["Method"] == "pps") & (lin_df["l"] == l) & (lin_df["delta"] == delta))
        )
    ][columns_to_keep]
    harmonic_df = harmonic_df[
        (harmonic_df["n_threads"] == n_threads) &
        (harmonic_df["k"] == k) & (
            (harmonic_df["Method"] == "mc") |
            ((harmonic_df["Method"] == "ew") & (harmonic_df["l"] == l)) |
            ((harmonic_df["Method"] == "pps") & (harmonic_df["l"] == l) & (harmonic_df["delta"] == delta))
        )
    ][columns_to_keep]

    # map the names of the methods
    lin_df["Method"] = lin_df["Method"].map(
        {
            "mc_baseline": "Reference",
            "mc": "MC-Exact",
            "ew": f"{framework}-LinEW",
            "pps": f"{framework}-LinPPS"
        }
    )
    harmonic_df["Method"] = harmonic_df["Method"].map(
        {
            "mc_baseline": "Reference",
            "mc": "MC-Exact",
            "ew": f"{framework}-HarmEW",
            "pps": f"{framework}-HarmPPS"
        }
    )

    # compute mean and std of times and errors across experiment repetitions
    lin_plot_df = lin_df.groupby(["Dataset", "Method"]).agg(
        Time = ("Time", "mean"),
        Time_std = ("Time", "std"),
        MAE = ("MAE", "mean"),
        MAE_std = ("MAE", "std")
    ).reset_index()
    
    harmonic_plot_df = harmonic_df.groupby(["Dataset", "Method"]).agg(
            Time = ("Time", "mean"),
            Time_std = ("Time", "std"),
            MAE = ("MAE", "mean"),
            MAE_std = ("MAE", "std")
    ).reset_index()

    # assign colors to methods
    colors = sns.color_palette("colorblind")
    palette = {
        "Reference": colors[3],
        "MC-Exact": colors[0],
        f"{framework}-LinEW": colors[1],
        f"{framework}-HarmEW": colors[1],
        f"{framework}-LinPPS": colors[2],
        f"{framework}-HarmPPS": colors[2]
    }

    # assign markers to datasets
    markers = {
        "ChG-Miner": "^",
        "SlashDot": "s",
        "Web-NotreDame": "d",
        "Web-Google*": "P",
        "Web-BerkStan*": "*",
        "Wiki-Talk*": "H"
    }

    # create ordered lists of methods and datasets for the plot legend
    methods_order_lin = ["MC-Exact", f"{framework}-LinEW", f"{framework}-LinPPS"]
    methods_order_harmonic = ["MC-Exact", f"{framework}-HarmEW", f"{framework}-HarmPPS"]
    datasets_order = ["ChG-Miner", "SlashDot", "Web-NotreDame", "Web-Google*", "Web-BerkStan*", "Wiki-Talk*"]

    # create and save the plots
    os.makedirs(args.output_dir, exist_ok=True)
    
    # times_k_l_plot(summaries_df, "lin", palette, n_threads, c, delta, methods_order_lin, datasets_order, Path(args.output_dir) / "lin_times_k_l.pdf", title=r"Running Time over $k$ and $\ell$")
    # times_k_l_plot(summaries_df, "harmonic", palette, n_threads, c, delta, methods_order_harmonic, datasets_order, Path(args.output_dir) / "harmonic_times_k_l.pdf", title=r"Running Time over $k$ and $\ell$")
    
    # errors_k_l_plot(summaries_df, "lin", palette, n_threads, c, delta, methods_order_lin, datasets_order, Path(args.output_dir) / "lin_errors_k_l.pdf", title=r"Error over $k$ and $\ell$")
    # errors_k_l_plot(summaries_df, "harmonic", palette, n_threads, c, delta, methods_order_harmonic, datasets_order, Path(args.output_dir) / "harmonic_errors_k_l.pdf", title=r"Error over $k$ and $\ell$")
    
    # times_configs_plot(summaries_df, colors, n_threads, datasets_order, Path(args.output_dir) / "harmonic_times_config.pdf", title=r"Running Time over Smaller $\ell$")
    # errors_configs_plot(summaries_df, colors, n_threads, datasets_order, Path(args.output_dir) / "harmonic_errors_config.pdf", title=r"Error over Smaller $\ell$")

    # times_errors_delta_plot(summaries_df, "harmonic", palette, n_threads, k, l, datasets_order, Path(args.output_dir) / "harmonic_times_errors_delta.pdf", title=r"Error and Time over $\delta$")
    # times_errors_delta_plot(summaries_df, "lin", palette, n_threads, k, l, datasets_order, Path(args.output_dir) / "lin_times_errors_delta.pdf", title=r"Error and Time over $\delta$")
    
    # times_errors_c_plot(summaries_df, palette, n_threads, k, l, datasets_order, Path(args.output_dir) / "lin_times_errors_c.pdf", title=r"Error and Time over $c$")
    # times_errors_delta_plots(summaries_df, palette, n_threads, k, l, datasets_order, Path(args.output_dir) / "times_errors_delta.pdf", title=r"Error and Running Time over $\delta$")
    
    times_errors_k_l_plot(summaries_df, "harmonic", palette, n_threads, c, delta, methods_order_harmonic, datasets_order, Path(args.output_dir) / "harmonic_errors_times_k_l.pdf", title=r"Harmonic Centrality Error and Running Time over $k$ and $\ell$")
    times_errors_k_l_plot(summaries_df, "lin", palette, n_threads, c, delta, methods_order_lin, datasets_order, Path(args.output_dir) / "lin_errors_times_k_l.pdf", title=r"Lin's Index Error and Running Time over $k$ and $\ell$")

    time_error_plots(lin_plot_df, harmonic_plot_df, palette, markers, methods_order_lin, methods_order_harmonic, datasets_order, Path(args.output_dir) / "summary_plot.pdf", title=r"Error over Running Time")
    
    times_errors_configs_plot(summaries_df, colors, n_threads, datasets_order, Path(args.output_dir) / "harmonic_errors_times_config.pdf", title=r"Harmonic Centrality Error and Running Time with $\ell = 1$")
    
    sensitivity_plot(summaries_df, palette, n_threads, k, l, datasets_order, Path(args.output_dir) / "sensitivity.pdf", title=r"Sensitivity to $\delta$ and $c$")