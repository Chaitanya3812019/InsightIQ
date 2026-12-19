"""Dashboard page and the JSON APIs it calls."""
from flask import (Blueprint, Response, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from plotly.offline import get_plotlyjs

from app.services.analytics import (apply_filters, compute_kpis, eda_summary,
                                    filter_options, forecast_revenue)
from app.services.charts import build_dashboard_charts, build_eda_charts
from app.services.dataset_service import (analysis_blocker, load_cleaned_dataframe,
                                          load_standard_frame)
from app.utils import (get_owned_dataset, log_history, login_required, set_active_dataset,
                       to_jsonable)

bp = Blueprint("analysis", __name__)


def read_filters(source):
    """Pick the dashboard filters out of query-string or JSON data."""
    return {
        "start": source.get("start") or None,
        "end": source.get("end") or None,
        "category": source.get("category") or None,
        "region": source.get("region") or None,
    }


def load_analysis(dataset_id, filters):
    """Common work for the APIs: dataset -> filtered data -> KPIs -> forecast."""
    dataset = get_owned_dataset(dataset_id)
    blocker = analysis_blocker(dataset)
    if blocker:
        abort(400, description=blocker)
    std_all = load_standard_frame(dataset)
    std = apply_filters(std_all, **filters)
    kpis = compute_kpis(std)
    forecast = forecast_revenue(kpis["monthly"])
    return dataset, std_all, std, kpis, forecast


# ------------------------------------------------------------- the page ----
@bp.route("/datasets/<int:dataset_id>/analytics")
@login_required
def analytics(dataset_id):
    dataset = get_owned_dataset(dataset_id)
    set_active_dataset(dataset_id)
    blocker = analysis_blocker(dataset)
    if blocker:
        flash(blocker, "warning")
        return redirect(url_for("datasets.quality", dataset_id=dataset_id))
    options = filter_options(load_standard_frame(dataset))
    return render_template("analysis/analytics.html", dataset=dataset, options=options)


@bp.route("/plotly.min.js")
def plotly_js():
    """Serve the Plotly JavaScript that ships inside the Python package.

    This guarantees the browser library matches the Python plotly version.
    """
    response = Response(get_plotlyjs(), mimetype="application/javascript")
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


# ------------------------------------------------------------- JSON APIs ----
@bp.route("/api/datasets/<int:dataset_id>/dashboard")
@login_required
def api_dashboard(dataset_id):
    filters = read_filters(request.args)
    _, _, std, kpis, forecast = load_analysis(dataset_id, filters)
    payload = {"kpis": kpis, "forecast": forecast, "rows": int(len(std)),
               "charts": build_dashboard_charts(kpis, forecast)}
    return jsonify(to_jsonable(payload))


@bp.route("/api/datasets/<int:dataset_id>/eda")
@login_required
def api_eda(dataset_id):
    dataset = get_owned_dataset(dataset_id)
    blocker = analysis_blocker(dataset)
    if blocker:
        abort(400, description=blocker)
    cleaned = load_cleaned_dataframe(dataset)
    eda = eda_summary(cleaned, load_standard_frame(dataset))
    return jsonify(to_jsonable({"eda": eda, "charts": build_eda_charts(eda)}))


@bp.route("/api/datasets/<int:dataset_id>/snapshot", methods=["POST"])
@login_required
def api_snapshot(dataset_id):
    filters = read_filters(request.get_json(silent=True) or {})
    dataset, _, std, kpis, _ = load_analysis(dataset_id, filters)
    summary = {
        "filters": {k: v for k, v in filters.items() if v},
        "total_revenue": kpis["total_revenue"], "total_profit": kpis["total_profit"],
        "total_orders": kpis["total_orders"],
        "average_order_value": kpis["average_order_value"],
        "mom_growth_pct": kpis["mom_growth_pct"],
    }
    log_history(session["user_id"], dataset_id, "kpi_snapshot",
                f"KPI snapshot of {dataset['original_filename']}", summary)
    return jsonify({"ok": True, "message": "Snapshot saved to your history."})
