"""4-year maintenance simulation page: past 2 years + next 2 years."""
import io
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import simulation as sim

st.set_page_config(page_title="Maintenance Simulation", layout="wide")

LABELS = ["Plan A", "Plan B", "Plan C", "Overhaul", "Breakdown (simulated)"]
EVENTS = sim.TYPES + [sim.BREAKDOWN]
COLORS = ["#257de0", "#f47230", "#00b894", "#6a4ce2", "#191919"]
SYMBOLS = ["circle", "square", "diamond", "star", "x"]
INK, GRID = "#444444", "#e6e6e6"

catalog = pd.read_csv("models_catalog.csv")
fleet = pd.read_csv("fleet_inventory.csv")
history = pd.read_csv("maintenance_history.csv")
start, today, end = sim.get_window(fleet)

st.title("Maintenance Simulation: Past 2 Years and Next 2 Years")
st.markdown(f"**{start:%d %b %Y}** to **{end:%d %b %Y}**, reference date **{today:%d %b %Y}**. "
            "Past jobs come from the history log, future jobs from the 4,000-hour rule. "
            "Breakdowns are simulated in both periods.")

# ---------- Inputs ----------
st.sidebar.header("Simulation Inputs")
beta = st.sidebar.slider("Weibull shape (β)", 1.0, 4.0, 2.5, 0.1, help="Above 1 means wear-out: older parts fail more often.")
eta = st.sidebar.slider("Weibull scale (η), hours", 6000, 30000, 12000, 500)
factor = st.sidebar.slider("Breakdown severity (× Plan B)", 1.0, 5.0, 2.5, 0.5, help="Labour, downtime and cost of one breakdown relative to Service Plan B.")
seed = st.sidebar.number_input("Random seed", 0, 9999, 42)
speed = st.sidebar.select_slider("Animation speed", ["Slow", "Normal", "Fast"], "Normal")
frame_ms = {"Slow": 700, "Normal": 350, "Fast": 150}[speed]

planned = sim.planned_events(catalog, fleet, history)
broken = sim.simulate_breakdowns(catalog, fleet, beta, eta, factor, int(seed))
events = pd.concat([planned, broken], ignore_index=True).sort_values("date")
kpi = sim.summary(events, fleet)

# ---------- KPI cards ----------
cols = st.columns(5)
for col, name, fmt in zip(cols, kpi.index.drop("Downtime (h)"),
                          ["{:,.0f}", "{:,.0f}", "{:,.0f}", "${:,.0f}", "{:.2f}%"]):
    col.metric({"Planned maintenance jobs": "Planned jobs", "Breakdowns (simulated)": "Simulated breakdowns", "Cost (USD)": "Cost", "Availability (%)": "Availability"}.get(name, name), fmt.format(kpi.loc[name, "Future"]))
    col.caption("Next 2 yrs. Past 2 yrs: " + fmt.format(kpi.loc[name, "Past"]).replace("$", "\\$"))

# ---------- Animation helpers ----------
edges = pd.date_range(start, periods=49, freq=pd.DateOffset(months=1))   # 24 months back + 24 ahead
mids = edges[:-1] + (edges[1:] - edges[:-1]) / 2


def controls(fig, height, top):
    """Play / Pause buttons, month slider and shared styling."""
    play = dict(frame=dict(duration=frame_ms, redraw=True), transition=dict(duration=0), fromcurrent=True)
    stop = dict(frame=dict(duration=0, redraw=True), mode="immediate", transition=dict(duration=0))
    fig.update_layout(
        height=height, template="plotly_white", font=dict(color=INK, size=13), barmode="stack", bargap=0.15,
        margin=dict(l=100, r=30, t=top, b=110), 
        legend=dict(orientation="h", x=0, y=1.0 + 45 / (height - top - 110), yanchor="bottom"),
        updatemenus=[dict(type="buttons", direction="left", x=0, y=-55 / (height - top - 110), xanchor="right", yanchor="top", pad=dict(r=10),
                          buttons=[dict(label="▶", method="animate", args=[None, play]),
                                   dict(label="❚❚", method="animate", args=[[None], stop])])],
        sliders=[dict(active=48, x=0, len=1, y=-35 / (height - top - 110), currentvalue=dict(prefix="Simulated date: "),
                      steps=[dict(label=f"{e:%b %Y}", method="animate", args=[[f"{e:%Y-%m-%d}"], stop]) for e in edges])])
    fig.update_xaxes(range=[start, end], gridcolor=GRID)
    fig.update_yaxes(gridcolor=GRID)
    fig.add_vrect(x0=today, x1=end, fillcolor="#257de0", opacity=0.05, line_width=0)
    fig.add_vline(x=today, line=dict(color=INK, width=1.5, dash="dash"))


# ---------- Fleet animation ----------
st.subheader("Fleet Simulation (40 compressors)")
st.caption("Press ▶ to run the four years month by month. The dashed line is the reference date; the shaded side is the future.")


@st.cache_data(show_spinner="Running simulation...")
def fleet_figure(events, frame_ms):
    def traces(until):
        e = events[events["date"] <= until]
        out = []
        for name, label, color, symbol in zip(EVENTS, LABELS, COLORS, SYMBOLS):
            x = e[e["event"] == name]
            out.append(go.Scatter(x=x["date"], y=x["model_code"], mode="markers", name=label, legendgroup=label,
                                  marker=dict(color=color, symbol=symbol, size=9, line=dict(color="white", width=1)),
                                  customdata=x[["hours", "man_hours", "cost_usd"]],
                                  hovertemplate="%{y}<br>%{x|%d %b %Y}<br>%{customdata[0]:,} h<br>%{customdata[1]} man-hours<br>$%{customdata[2]:,.0f}<extra>" + label + "</extra>"))
        for name, label, color in zip(EVENTS, LABELS, COLORS):
            x = e[e["event"] == name]
            total = x.groupby(pd.cut(x["date"], edges, labels=False, include_lowest=True))["man_hours"].sum().reindex(range(48), fill_value=0)
            out.append(go.Bar(x=mids, y=total, name=label, legendgroup=label, showlegend=False, marker_color=color,
                              hovertemplate="%{x|%b %Y}: %{y:,.0f} man-hours<extra>" + label + "</extra>"))
        grid = edges[edges <= until]
        for mask, label, color in [(e["event"] != sim.BREAKDOWN, "Planned maintenance cost", COLORS[0]), (e["event"] == sim.BREAKDOWN, "Breakdown cost", COLORS[4])]:
            x = e[mask]
            out.append(go.Scatter(x=grid, y=[x.loc[x["date"] <= g, "cost_usd"].sum() for g in grid], mode="lines", name=label, showlegend=False,
                                  line=dict(color=color, width=2.5), hovertemplate="%{x|%b %Y}: $%{y:,.0f}<extra>" + label + "</extra>"))
        return out

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.58, 0.21, 0.21], vertical_spacing=0.05,
                        subplot_titles=["Maintenance timeline by machine", "Man-hours per month", "Cumulative cost (USD): planned (blue), breakdown (black)"])
    full = traces(end)
    for i, t in enumerate(full):
        fig.add_trace(t, row=1 if i < 5 else 2 if i < 10 else 3, col=1)
    fig.frames = [go.Frame(data=traces(e), traces=list(range(12)), name=f"{e:%Y-%m-%d}") for e in edges]
    monthly = events.groupby(pd.cut(events["date"], edges, labels=False, include_lowest=True))["man_hours"].sum().max()
    cost = events.assign(b=events["event"] == sim.BREAKDOWN).groupby("b")["cost_usd"].sum().max()
    fig.update_yaxes(categoryorder="array", categoryarray=list(fleet["model_code"])[::-1], range=[-0.7, 39.7], tickfont=dict(size=11), dtick=1, row=1, col=1)
    fig.update_yaxes(range=[0, monthly * 1.08], row=2, col=1)
    fig.update_yaxes(range=[0, cost * 1.08], tickprefix="$", row=3, col=1)
    controls(fig, 1200, 110)
    return fig


st.plotly_chart(fleet_figure(events, frame_ms), theme=None, width="stretch", key="fleet")

# ---------- Single machine animation ----------
st.subheader("Single Machine Simulation")
model = st.selectbox("Compressor:", fleet["model_code"], index=int(fleet.index[fleet["model_code"] == "ZR-750"][0]))
device = fleet[fleet["model_code"] == model].iloc[0]
st.caption("The line is operating hours since the last planned maintenance. It climbs with use and drops to zero at every 4,000-hour threshold.")


def machine_figure():
    rate, now = device["daily_operating_hours"], device["current_hours"]
    first = max(0, now - rate * (today - start).days)
    last = now + rate * (end - today).days
    when = lambda h: today + pd.Timedelta(days=(h - now) / rate)
    points = []
    h = first
    while h < last:
        points.append((when(h), h % sim.STEP))
        nxt = (h // sim.STEP + 1) * sim.STEP
        if h + 7 * rate >= nxt and nxt <= last:
            points += [(when(nxt), sim.STEP), (when(nxt), 0)]
            h = nxt + 0.001
        else:
            h += 7 * rate
    line = pd.DataFrame(points, columns=["date", "age"])
    mine = events[events["model_code"] == model]

    def traces(until):
        l = line[line["date"] <= until]
        out = [go.Scatter(x=l["date"], y=l["age"], mode="lines", name="Hours since last PM", line=dict(color="#8a8a8a", width=2),
                          hovertemplate="%{x|%d %b %Y}: %{y:,.0f} h<extra></extra>")]
        for name, label, color, symbol in zip(EVENTS, LABELS, COLORS, SYMBOLS):
            x = mine[(mine["event"] == name) & (mine["date"] <= until)]
            y = x["hours"] % sim.STEP if name == sim.BREAKDOWN else [sim.STEP] * len(x)
            out.append(go.Scatter(x=x["date"], y=y, mode="markers", name=label, customdata=x[["hours", "cost_usd"]],
                                  marker=dict(color=color, symbol=symbol, size=13, line=dict(color="white", width=1)),
                                  hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]:,} h<br>$%{customdata[1]:,.0f}<extra>" + label + "</extra>"))
        return out

    fig = go.Figure(data=traces(end), frames=[go.Frame(data=traces(e), traces=list(range(6)), name=f"{e:%Y-%m-%d}") for e in edges])
    fig.update_yaxes(range=[0, 4500], title="Operating hours")
    controls(fig, 520, 70)
    return fig


st.plotly_chart(machine_figure(), theme=None, width="stretch", key="machine")

# ---------- Tables ----------
st.subheader("Past 2 Years and Next 2 Years")
st.dataframe(kpi.rename(columns={"Past": "Past 2 years", "Future": "Next 2 years"}), width="stretch")

mc = sim.monte_carlo(catalog, fleet, beta, eta, factor)
st.markdown(f"**200 random runs, next 2 years:** {mc['breakdowns'].mean():.1f} breakdowns on average "
            f"(90% of runs between {mc['breakdowns'].quantile(.05):.0f} and {mc['breakdowns'].quantile(.95):.0f}), "
            f"average breakdown cost \\${mc['cost_usd'].mean():,.0f}.")

table = events.assign(date=events["date"].dt.date)
with st.expander("All events"):
    st.dataframe(table, hide_index=True, width="stretch")

assumptions = pd.DataFrame([["Reference date", str(today.date())], ["Weibull shape (beta)", beta], ["Weibull scale (eta), hours", eta],
                            ["Breakdown severity (x Plan B)", factor], ["Random seed", seed],
                            ["Breakdowns", "Simulated in both periods, not observed"]], columns=["Input", "Value"]).astype(str)
buffer = io.BytesIO()
with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
    for name, df in [("Summary", kpi.reset_index(names="KPI")), ("Past 2 years", table[table["period"] == "Past"]),
                     ("Next 2 years", table[table["period"] == "Future"]), ("Monte Carlo", mc), ("Assumptions", assumptions),
                     ("Fleet", fleet), ("Catalog", catalog), ("Full history", history)]:
        df.to_excel(writer, sheet_name=name, index=False)
        sheet = writer.sheets[name]
        sheet.freeze_panes = "A2"
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = min(45, max(len(str(c.value or "")) for c in column) + 2)
st.download_button("Download Excel data", buffer.getvalue(), "maintenance_simulation.xlsx")
