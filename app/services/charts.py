"""Build Plotly figures. Python makes the figure, the browser draws it."""
import json

import plotly.graph_objects as go

PALETTE = ["#4f46e5", "#06b6d4", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#ec4899"]


def _finish(fig, title, height=340):
    fig.update_layout(
        title={"text": title, "x": 0.02, "font": {"size": 16}},
        template="plotly_white",
        height=height,
        margin={"l": 55, "r": 20, "t": 50, "b": 45},
        legend={"orientation": "h", "y": -0.2},
        colorway=PALETTE,
    )
    # to_json() makes sure numpy values are converted; json.loads gives a dict
    return json.loads(fig.to_json())


def _month_start(label):
    """'2024-03' -> '2024-03-01' so Plotly treats the axis as dates."""
    return f"{label}-01"


def revenue_trend(monthly, forecast):
    if not monthly:
        return None
    x = [_month_start(m["month"]) for m in monthly]
    y = [m["revenue"] for m in monthly]
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines+markers", name="Revenue",
                               line={"width": 3}))
    if forecast:
        fx = [x[-1]] + [_month_start(label) for label in forecast["labels"]]
        fy = [y[-1]] + forecast["values"]
        fig.add_trace(go.Scatter(x=fx, y=fy, mode="lines+markers", name="Forecast (trend)",
                                 line={"dash": "dash", "width": 3}))
    fig.update_xaxes(tickformat="%b %Y")
    fig.update_yaxes(title="Revenue")
    return _finish(fig, "Monthly revenue and 3-month trend forecast")


def revenue_vs_profit(monthly):
    if not monthly or "profit" not in monthly[0]:
        return None
    x = [_month_start(m["month"]) for m in monthly]
    fig = go.Figure([
        go.Bar(x=x, y=[m["revenue"] for m in monthly], name="Revenue"),
        go.Bar(x=x, y=[m["profit"] for m in monthly], name="Profit"),
    ])
    fig.update_layout(barmode="group")
    fig.update_xaxes(tickformat="%b %Y")
    return _finish(fig, "Revenue vs profit by month")


def top_products(products):
    if not products:
        return None
    fig = go.Figure(go.Bar(
        x=[p["revenue"] for p in products],
        y=[p["name"] for p in products],
        orientation="h",
    ))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="Revenue")
    return _finish(fig, "Top products by revenue")


def category_share(categories):
    if not categories:
        return None
    fig = go.Figure(go.Pie(
        labels=[c["name"] for c in categories],
        values=[c["revenue"] for c in categories],
        hole=0.45,
    ))
    return _finish(fig, "Revenue share by category")


def region_revenue(regions):
    if not regions:
        return None
    fig = go.Figure(go.Bar(x=[r["name"] for r in regions], y=[r["revenue"] for r in regions]))
    fig.update_yaxes(title="Revenue")
    return _finish(fig, "Revenue by region")


def correlation_heatmap(correlation):
    if not correlation:
        return None
    fig = go.Figure(go.Heatmap(
        z=correlation["matrix"], x=correlation["columns"], y=correlation["columns"],
        zmin=-1, zmax=1, colorscale="RdBu", reversescale=True,
        texttemplate="%{z:.2f}",
    ))
    fig.update_yaxes(autorange="reversed")
    return _finish(fig, "Correlation between numeric columns", height=420)


def revenue_histogram(histogram):
    if not histogram:
        return None
    fig = go.Figure(go.Bar(x=histogram["centers"], y=histogram["counts"]))
    fig.update_xaxes(title="Revenue per row")
    fig.update_yaxes(title="Number of rows")
    return _finish(fig, "Distribution of revenue per row")


def build_dashboard_charts(kpis, forecast):
    charts = {
        "revenue_trend": revenue_trend(kpis["monthly"], forecast),
        "revenue_vs_profit": revenue_vs_profit(kpis["monthly"]),
        "top_products": top_products(kpis["top_products"]),
        "category_share": category_share(kpis["top_categories"]),
        "region_revenue": region_revenue(kpis["top_regions"]),
    }
    return {name: figure for name, figure in charts.items() if figure}


def build_eda_charts(eda):
    charts = {
        "correlation": correlation_heatmap(eda["correlation"]),
        "histogram": revenue_histogram(eda["histogram"]),
    }
    return {name: figure for name, figure in charts.items() if figure}
