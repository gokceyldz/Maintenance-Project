"""
Simulation engine: 2 years back + 2 years ahead of the reference date.

Planned maintenance (PM)
  past   : read from maintenance_history.csv
  future : projected with the 4,000-hour threshold rule used in app.py
Breakdowns
  simulated on both sides with a Weibull time-to-failure. The history file has
  no breakdown records, so breakdowns are ALWAYS simulated, never observed.
"""
import numpy as np
import pandas as pd

STEP = 4000
TYPES = ["Service Plan A (Check A)", "Service Plan B (Check B)",
         "Service Plan C (Check C)", "Major Overhaul (Check D)"]
BREAKDOWN = "Breakdown (simulated)"


def package_for(hour):
    """Maintenance package of a threshold hour (same modulo rule as app.py)."""
    if hour % 32000 == 0:
        return TYPES[3]
    if hour % 16000 == 0:
        return TYPES[2]
    if hour % 8000 == 0:
        return TYPES[1]
    return TYPES[0]


def get_window(fleet, years=2):
    today = pd.to_datetime(fleet["last_updated"]).max()
    offset = pd.DateOffset(years=years)
    return today - offset, today, today + offset


def planned_events(catalog, fleet, history, years=2):
    """All planned maintenance in the window, with labour, downtime and cost."""
    start, today, end = get_window(fleet, years)

    past = history[["device_id", "model_code", "maintenance_done", "maintenance_hours", "date"]].copy()
    past.columns = ["device_id", "model_code", "event", "hours", "date"]
    past["date"] = pd.to_datetime(past["date"])
    past = past[(past["date"] >= start) & (past["date"] <= today)]
    past["period"] = "Past"

    rows = []
    for d in fleet.itertuples():
        hour = (d.current_hours // STEP + 1) * STEP
        while True:
            days = int((hour - d.current_hours) / d.daily_operating_hours)
            date = today + pd.Timedelta(days=days)
            if date > end:
                break
            rows.append([d.device_id, d.model_code, package_for(hour), hour, date, "Future"])
            hour += STEP
    future = pd.DataFrame(rows, columns=["device_id", "model_code", "event", "hours", "date", "period"])

    events = pd.concat([past, future], ignore_index=True)
    cost = catalog.rename(columns={"maintenance_type": "event"})
    cost = cost[["model_code", "event", "man_hours", "downtime_hours", "cost_usd"]]
    return events.merge(cost, on=["model_code", "event"], how="left")


def simulate_breakdowns(catalog, fleet, beta, eta, factor, seed, years=2):
    """
    One random run. Every PM or repair makes the machine 'as good as new', so
    each 4,000-hour cycle restarts the Weibull clock (beta = shape, eta = scale).
    A breakdown needs `factor` times the resources of the model's Service Plan B.
    """
    rng = np.random.default_rng(seed)
    start, today, end = get_window(fleet, years)
    plan_b = catalog[catalog["maintenance_type"] == TYPES[1]].set_index("model_code")
    rows = []
    for d in fleet.itertuples():
        rate = d.daily_operating_hours
        first = max(0, d.current_hours - rate * (today - start).days)
        last = d.current_hours + rate * (end - today).days
        b = plan_b.loc[d.model_code]
        cycle = (first // STEP) * STEP
        while cycle < last:
            t = cycle + eta * rng.weibull(beta)
            while t < cycle + STEP:
                if first <= t <= last:
                    date = today + pd.Timedelta(days=(t - d.current_hours) / rate)
                    rows.append([d.device_id, d.model_code, BREAKDOWN, round(t), date.normalize(),
                                 "Past" if t <= d.current_hours else "Future",
                                 round(b.man_hours * factor, 1), round(b.downtime_hours * factor, 1),
                                 round(b.cost_usd * factor, 2)])
                t += eta * rng.weibull(beta)
            cycle += STEP
    return pd.DataFrame(rows, columns=["device_id", "model_code", "event", "hours", "date", "period",
                                       "man_hours", "downtime_hours", "cost_usd"])


def operating_hours(fleet, years=2):
    """Fleet operating hours in the past and future halves of the window."""
    start, today, end = get_window(fleet, years)
    past = np.minimum(fleet["current_hours"], fleet["daily_operating_hours"] * (today - start).days).sum()
    future = (fleet["daily_operating_hours"] * (end - today).days).sum()
    return {"Past": past, "Future": future}


def summary(events, fleet):
    """KPI table: past 2 years against next 2 years."""
    hours = operating_hours(fleet)
    out = {}
    for period in ["Past", "Future"]:
        e = events[events["period"] == period]
        broken = e["event"] == BREAKDOWN
        out[period] = {
            "Planned maintenance jobs": int((~broken).sum()),
            "Breakdowns (simulated)": int(broken.sum()),
            "Man-hours": round(e["man_hours"].sum(), 1),
            "Downtime (h)": round(e["downtime_hours"].sum(), 1),
            "Cost (USD)": round(e["cost_usd"].sum(), 2),
            "Availability (%)": round(100 * hours[period] / (hours[period] + e["downtime_hours"].sum()), 2),
        }
    return pd.DataFrame(out)


def monte_carlo(catalog, fleet, beta, eta, factor, runs=200):
    """Repeat the random run; return future breakdown count and cost per run."""
    rows = []
    for s in range(runs):
        b = simulate_breakdowns(catalog, fleet, beta, eta, factor, seed=s)
        b = b[b["period"] == "Future"]
        rows.append([len(b), b["cost_usd"].sum()])
    return pd.DataFrame(rows, columns=["breakdowns", "cost_usd"])
