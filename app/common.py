from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

EXPORT = Path(__file__).parent.parent / "data" / "export"


@st.cache_data(max_entries=20)
def read(name, cik, modified):
    filters = [("cik", "==", cik)] if cik else None
    df = pd.read_parquet(EXPORT / f"{name}.parquet", filters=filters)
    for col in ["period_start", "period_end", "previous_period_end"]:
        if col in df:
            df[col] = pd.to_datetime(df[col])
    return df


def load(name, cik=None):
    # the modified time makes the cache reload after a new export
    return read(name, cik, (EXPORT / f"{name}.parquet").stat().st_mtime)


def money(x):
    if pd.isna(x):
        return "not reported"
    sign = "-" if x < 0 else ""
    x = abs(x)
    for size, letter in [(1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")]:
        if x >= size:
            return f"{sign}${x / size:.1f}{letter}"
    return f"{sign}${x:.0f}"


def money_change(x):
    if pd.isna(x):
        return "n/a"
    return money(x) if x < 0 else "+" + money(x)


def percent(x):
    return "n/a" if pd.isna(x) else f"{x:.1%}"


def growth(x):
    return "n/a" if pd.isna(x) else f"{x:+.1%}"


def points(x):
    return "n/a" if pd.isna(x) else f"{x * 100:+.1f} pts"


def ratio(x):
    return "n/a" if pd.isna(x) else f"{x:.2f}"


def day(x):
    return "n/a" if pd.isna(x) else f"{x:%b} {x.day}, {x.year}"


# df needs the columns date, series and value
def line_chart(df, show, max_gap=400):
    if df["value"].isna().all():
        st.info("Not reported")
        return

    names = list(df["series"].unique())
    df = df.sort_values(["series", "date"])
    # if a period is missing, add an empty row so the line breaks there
    late = df[df.groupby("series")["date"].diff().dt.days > max_gap]
    empty = late.assign(date=late["date"] - pd.Timedelta(days=1), value=None)
    df = pd.concat([df, empty.astype({"value": float})]).sort_values(["series", "date"])
    df["shown"] = df["value"].map(show)

    if show is money:
        labels = "replace(format(datum.value, '$.3~s'), 'G', 'B')"
    elif show is ratio:
        labels = "format(datum.value, '.3~f')"
    else:
        labels = "format(datum.value, '.0%')"

    # year labels go in the middle of the year, so dec 31, 2025 doesn't look like 2026
    middles = [alt.DateTime(year=y, month=7) for y in range(df["date"].min().year, df["date"].max().year + 1)]
    x = alt.X("date:T", title=None, axis=alt.Axis(format="%Y", values=middles, ticks=False, grid=False))
    y = alt.Y("value:Q", title=None, axis=alt.Axis(labelExpr=labels, tickCount=5))
    legend = alt.Legend(title=None, orient="top") if len(names) > 1 else None
    color = alt.Color("series:N", sort=names, legend=legend)
    shape = alt.Shape("series:N", sort=names, legend=legend)

    hover = alt.selection_point(on="pointerover", nearest=True, empty=False, clear="pointerout")
    lines = alt.Chart(df).mark_line(strokeWidth=2).encode(x, y, color)
    dots = alt.Chart(df.dropna(subset="value")).mark_point(filled=True, opacity=1).encode(
        x, y, color, shape,
        size=alt.condition(hover, alt.value(130), alt.value(35)),
        tooltip=[
            alt.Tooltip("series:N", title="Line"),
            alt.Tooltip("date:T", title="Period end", format="%b %-d, %Y"),
            alt.Tooltip("shown:N", title="Value"),
        ],
    ).add_params(hover)
    st.altair_chart(lines + dots, height=280)
