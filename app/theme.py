"""Validated chart colours for light and dark mode.

Every set here passed the dataviz palette validator:
- SEVERITY is an ordinal single-hue ramp for IUCN categories (more threatened is
  darker on light surfaces, brighter on dark surfaces). The official IUCN colours
  were rejected because yellow (VU) and yellow-green (NT) are indistinguishable
  for colour-blind readers.
- SERIES holds the first three categorical slots, which stay distinguishable even
  when every pair is visible at once (maps, scatter plots).
"""

from __future__ import annotations

import numbers

import streamlit as st

_SEVERITY = {
    "light": {"LC": "#86b6ef", "NT": "#5598e7", "VU": "#2a78d6", "EN": "#1c5cab",
              "CR": "#0d366b", "EW": "#0d366b", "EX": "#0d366b",
              "DD": "#b5b4ad", "NE": "#b5b4ad"},
    "dark": {"LC": "#184f95", "NT": "#3987e5", "VU": "#6da7ec", "EN": "#9ec5f4",
             "CR": "#cde2fb", "EW": "#cde2fb", "EX": "#cde2fb",
             "DD": "#6b6a64", "NE": "#6b6a64"},
}

_SERIES = {
    "light": ["#2a78d6", "#eb6834", "#1baf7a"],
    "dark": ["#3987e5", "#d95926", "#199e70"],
}

# Each group keeps one colour everywhere in the app.
GROUP_SLOTS = {"Other": 0, "Least Concern / other": 0, "Threatened": 1, "Near Threatened": 2}


def mode() -> str:
    """The theme the page actually renders in.

    A theme pinned in .streamlit/config.toml wins. st.context.theme reflects the
    browser's preference, which can differ from a pinned theme, so it is only
    consulted when no base theme is configured.
    """
    base = st.get_option("theme.base")
    if base in {"light", "dark"}:
        return base
    try:
        theme_type = st.context.theme.type
    except AttributeError:
        theme_type = None
    return "dark" if theme_type == "dark" else "light"


def severity_color(code: str) -> str:
    return _SEVERITY[mode()].get(code, _SEVERITY[mode()]["NE"])


def severity_map() -> dict[str, str]:
    return dict(_SEVERITY[mode()])


def series(index: int) -> str:
    return _SERIES[mode()][index]


def group_color(group: str) -> str:
    return series(GROUP_SLOTS.get(group, 0))


def hex_to_rgb(color: str) -> list[int]:
    color = color.lstrip("#")
    return [int(color[i:i + 2], 16) for i in (0, 2, 4)]


def style_figure(fig, height: int = 340):
    """Thin marks, rounded bar ends, recessive chrome."""
    fig.update_layout(
        height=height,
        margin={"l": 8, "r": 8, "t": 48, "b": 8},
        bargap=0.35,
        barcornerradius=4,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1,
                "title": None},
        hoverlabel={"namelength": -1},
    )
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(title=None, gridwidth=1, zeroline=False)
    return fig


def surface() -> str:
    """Background the charts sit on, used for the 2px gap between stacked segments."""
    return "#0e1117" if mode() == "dark" else "#ffffff"


def integer_axis(fig, axis: str = "x"):
    """Counts are whole numbers, so never show fractional ticks."""
    update = fig.update_xaxes if axis == "x" else fig.update_yaxes
    update(tickformat=",d", rangemode="tozero")
    values = []
    for trace in fig.data:
        data = getattr(trace, axis)
        if data is not None:
            values.extend(float(v) for v in data if isinstance(v, numbers.Real))
    if values and max(values) <= 10:
        update(dtick=1)
    return fig
