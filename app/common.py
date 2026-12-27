from html import escape
from pathlib import Path
from urllib.parse import quote

import altair as alt
import pandas as pd
import streamlit as st

EXPORT = Path(__file__).parent.parent / "data" / "export"
COLORS = ["#4a6fd4", "#bf800a", "#1f9a7c", "#d4574e"]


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


def chip(text, good=None):
    kind = "" if good is None else " good" if good else " bad"
    return f'<span class="chip{kind}">{escape(text)}</span>'


# a card with a number, how it changed, and a small chart of the last years.
# good says if the change is a good thing, None leaves it grey
def card(label, value, change, good, years, show, color, bars=False, help=""):
    values = years["value"].astype(float)
    low, high = min(values.min(), 0), max(values.max(), 0)
    if not bars and len(values.dropna()):
        # lines don't have to start at zero, a bit of room makes the shape easier to see
        low, high = values.min(), values.max()
        low -= (high - low) * 0.25
    span = (high - low) or 1
    heights = (values - low) / span * 100

    if values.isna().all():
        chart = '<div class="spark none">No numbers to draw</div>'
    else:
        slots = ""
        for date, v, h in zip(years["date"], values, heights):
            tip = f"{date:%b %Y}: {show(v)}"
            zero = -low / span * 100
            bar = ""
            if bars and pd.notna(v):
                last = " last" if date == years["date"].max() else ""
                bar = f'<i class="bar{last}" style="bottom:{min(h, zero):.1f}%;height:{max(abs(h - zero), 1.5):.1f}%"></i>'
            slots += f'<div class="slot" data-tip="{escape(tip)}">{bar}</div>'
        shape = ""
        if not bars:
            n = len(values)
            # each run of years without a gap is its own line
            run, runs = [], []
            for i, h in enumerate(heights):
                if pd.isna(h):
                    runs, run = runs + [run], []
                else:
                    run.append(((i + 0.5) / n * 100, 100 - h))
            for run in filter(None, runs + [run]):
                if len(run) == 1:
                    run = [(run[0][0] - 1, run[0][1]), (run[0][0] + 1, run[0][1])]
                line = " L".join(f"{x:.1f} {y:.1f}" for x, y in run)
                shape += (
                    f'<path fill="{color}" fill-opacity=".13" d="M{line} L{run[-1][0]:.1f} 100 L{run[0][0]:.1f} 100 Z"/>'
                    f'<path fill="none" stroke="{color}" stroke-width="1.5" vector-effect="non-scaling-stroke" d="M{line}"/>'
                )
            # st.html removes svg tags, but a background image is fine
            shape = quote(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none">'
                f"{shape}</svg>"
            )
            shape = f"background-image:url('data:image/svg+xml,{shape}')"
        chart = f'<div class="spark" style="{shape}">{slots}</div>'

    change = "" if change == "n/a" else chip(change, good)
    st.html(
        f'<div class="card" style="--c:{color}"><div class="top"><div>'
        f'<div class="label" title="{escape(help)}">{escape(label)}</div>'
        f'<div class="value">{escape(value)}</div></div>{change}</div>{chart}</div>'
    )


# df needs the columns date, series and value
def line_chart(df, show, max_gap=400, area=False):
    if df.empty or df["value"].isna().all():
        st.html('<div class="empty">Not reported</div>')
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
    first, last = df["date"].min().year, df["date"].max().year
    middles = [alt.DateTime(year=y, month=7) for y in range(last, first - 1, -2 if last - first > 10 else -1)]
    quiet = dict(domain=False, ticks=False, labelColor="#85868c", labelFontSize=11)
    x = alt.X("date:T", title=None, axis=alt.Axis(format="%Y", values=middles, grid=False, labelPadding=8, **quiet))
    y = alt.Y("value:Q", title=None, axis=alt.Axis(
        labelExpr=labels, tickCount=4, gridColor="#f0f0f2", labelPadding=8, **quiet
    ))
    color = alt.Color("series:N", scale=alt.Scale(domain=names, range=COLORS), legend=(
        alt.Legend(title=None, orient="top", symbolType="circle", labelColor="#55565c", labelFontSize=11, offset=4)
        if len(names) > 1 else None
    ))

    hover = alt.selection_point(on="pointerover", nearest=True, empty=False, clear="pointerout", fields=["date", "series"])
    real = alt.Chart(df.dropna(subset="value"))
    layers = []
    if area:
        fill = alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0, stops=[
            alt.GradientStop(color="rgba(74,111,212,0)", offset=0), alt.GradientStop(color="rgba(74,111,212,0.2)", offset=1),
        ])
        layers.append(alt.Chart(df).mark_area(color=fill).encode(x, y))
    layers.append(alt.Chart(df).mark_line(strokeWidth=2, strokeCap="round", strokeJoin="round").encode(x, y, color))
    if len(names) > 1:
        ends = df.dropna(subset="value").groupby("series").tail(1).sort_values("value")
        # skip a name that would land on top of the one below it, the legend still has it
        gap = (df["value"].max() - min(df["value"].min(), 0)) * 0.09
        ends = ends[~(ends["value"].diff() < gap)]
        layers.append(alt.Chart(ends).mark_text(align="left", dx=6, fontSize=11, color="#55565c").encode(x, y, text="series:N"))
    layers.append(real.mark_rule(color="#c9cad0").encode(x, opacity=alt.condition(hover, alt.value(1), alt.value(0))))
    layers.append(real.mark_point(filled=True, size=80, stroke="white", strokeWidth=2).encode(
        x, y, color,
        opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[
            alt.Tooltip("series:N", title="Company"),
            alt.Tooltip("date:T", title="Period end", format="%b %-d, %Y"),
            alt.Tooltip("shown:N", title="Value"),
        ],
    ).add_params(hover))
    chart = alt.layer(*layers).configure_view(strokeWidth=0).configure(background="transparent")
    st.altair_chart(chart, height="stretch")
