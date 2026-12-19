"""PDF / Excel reports, the reports page and the history page."""
import uuid
from datetime import datetime
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, redirect, render_template, send_file,
                   session, url_for)

from app.db import execute, query_all, query_one
from app.services.ai_service import build_facts, local_insights
from app.services.analytics import compute_kpis, forecast_revenue
from app.services.dataset_service import (analysis_blocker, load_cleaned_dataframe,
                                          load_standard_frame)
from app.services.report_service import create_excel_report, create_pdf_report
from app.utils import (describe_history, get_owned_dataset, log_history, login_required,
                       user_folder)

bp = Blueprint("reports", __name__)

EXTENSIONS = {"pdf": "pdf", "excel": "xlsx"}


@bp.route("/reports")
@login_required
def index():
    uid = session["user_id"]
    datasets = query_all(
        "SELECT id, original_filename, status, row_count, uploaded_at FROM datasets "
        "WHERE user_id = %s ORDER BY uploaded_at DESC, id DESC", (uid,))
    reports = query_all(
        "SELECT r.*, d.original_filename FROM reports r JOIN datasets d ON d.id = r.dataset_id "
        "WHERE r.user_id = %s ORDER BY r.created_at DESC, r.id DESC LIMIT 100", (uid,))
    return render_template("reports/index.html", datasets=datasets, reports=reports)


@bp.route("/datasets/<int:dataset_id>/report/<kind>", methods=["POST"])
@login_required
def create_report(dataset_id, kind):
    if kind not in EXTENSIONS:
        abort(404)
    dataset = get_owned_dataset(dataset_id)
    blocker = analysis_blocker(dataset)
    if blocker:
        flash(blocker, "warning")
        return redirect(url_for("datasets.quality", dataset_id=dataset_id))

    std = load_standard_frame(dataset)
    kpis = compute_kpis(std)
    forecast = forecast_revenue(kpis["monthly"])
    cleaning = dataset["cleaning_log"] or {}
    facts = build_facts(kpis, forecast, dataset["original_filename"], cleaning.get("summary"))
    context = {
        "dataset_name": dataset["original_filename"],
        "kpis": kpis,
        "forecast": forecast,
        "insights": local_insights(facts),      # reports use the offline, always-free insights
        "cleaning": cleaning.get("summary"),
        "cleaning_log": cleaning.get("steps"),
        "currency": current_app.config["CURRENCY"],
    }

    stored_name = f"{uuid.uuid4().hex}.{EXTENSIONS[kind]}"
    path = user_folder("REPORT_FOLDER", session["user_id"]) / stored_name
    if kind == "pdf":
        create_pdf_report(path, context)
    else:
        context["cleaned_df"] = load_cleaned_dataframe(dataset)
        create_excel_report(path, context)

    base_name = Path(dataset["original_filename"]).stem
    download_name = f"insightiq_{base_name}_{datetime.now():%Y%m%d_%H%M}.{EXTENSIONS[kind]}"
    execute(
        "INSERT INTO reports (user_id, dataset_id, report_type, download_name, "
        "stored_filename) VALUES (%s, %s, %s, %s, %s)",
        (session["user_id"], dataset_id, kind, download_name, stored_name),
    )
    log_history(session["user_id"], dataset_id, "report",
                f"Created {kind.upper()} report", {"file": download_name})
    return send_file(path, as_attachment=True, download_name=download_name)


def get_owned_report(report_id):
    report = query_one("SELECT * FROM reports WHERE id = %s AND user_id = %s",
                       (report_id, session["user_id"]))
    if report is None:
        abort(404)
    return report


@bp.route("/reports/<int:report_id>/download")
@login_required
def download_report(report_id):
    report = get_owned_report(report_id)
    path = user_folder("REPORT_FOLDER", session["user_id"]) / report["stored_filename"]
    if not path.exists():
        abort(404)
    return send_file(path, as_attachment=True, download_name=report["download_name"])


@bp.route("/reports/<int:report_id>/delete", methods=["POST"])
@login_required
def delete_report(report_id):
    report = get_owned_report(report_id)
    (user_folder("REPORT_FOLDER", session["user_id"]) / report["stored_filename"]).unlink(
        missing_ok=True)
    execute("DELETE FROM reports WHERE id = %s AND user_id = %s", (report_id, session["user_id"]))
    flash("Report deleted.", "info")
    return redirect(url_for("reports.index"))


@bp.route("/history")
@login_required
def history():
    uid = session["user_id"]
    analyses = query_all(
        "SELECT h.*, d.original_filename FROM analysis_history h "
        "JOIN datasets d ON d.id = h.dataset_id WHERE h.user_id = %s "
        "ORDER BY h.created_at DESC, h.id DESC LIMIT 100", (uid,))
    for row in analyses:
        row["description"] = describe_history(row)
    questions = query_all(
        "SELECT q.*, d.original_filename FROM saved_queries q "
        "JOIN datasets d ON d.id = q.dataset_id WHERE q.user_id = %s "
        "ORDER BY q.created_at DESC, q.id DESC LIMIT 50", (uid,))
    return render_template("reports/history.html", analyses=analyses, questions=questions)
