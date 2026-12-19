"""AI Business Assistant: the page and its JSON APIs."""
from flask import (Blueprint, abort, current_app, flash, jsonify, redirect, render_template,
                   request, session, url_for)

from app.db import execute, query_all
from app.routes.analysis import load_analysis, read_filters
from app.services.ai_service import (AIServiceError, ai_enabled, answer_question, build_facts,
                                     call_llm, focus_from_question, generate_insights)
from app.services.dataset_service import analysis_blocker
from app.utils import (get_owned_dataset, log_history, login_required, set_active_dataset,
                       to_jsonable)

bp = Blueprint("ai", __name__)


@bp.route("/datasets/<int:dataset_id>/assistant")
@login_required
def assistant(dataset_id):
    dataset = get_owned_dataset(dataset_id)
    set_active_dataset(dataset_id)
    blocker = analysis_blocker(dataset)
    if blocker:
        flash(blocker, "warning")
        return redirect(url_for("datasets.quality", dataset_id=dataset_id))
    history = query_all(
        "SELECT question, answer, answer_source, created_at FROM saved_queries "
        "WHERE dataset_id = %s AND user_id = %s ORDER BY created_at DESC, id DESC LIMIT 20",
        (dataset_id, session["user_id"]))
    return render_template(
    "ai/assistant.html",
    dataset=dataset,
    history=history,
    model=current_app.config["AI_MODEL"],
    ai_configured=ai_enabled()
)

@bp.route("/api/ai/test", methods=["POST"])
@login_required
def api_test_connection():
    """Send one tiny request to the AI provider to check the .env settings."""
    if not ai_enabled():
        return jsonify({"ok": False, "configured": False,
                        "message": "No AI_API_KEY is set in .env, so the assistant uses its "
                                   "built-in offline analyst. Add a key and restart the server."})
    try:
        reply = call_llm([{"role": "user", "content": "Reply with the single word: OK"}])
    except AIServiceError as error:
        return jsonify({"ok": False, "configured": True, "message": str(error)})
    return jsonify({"ok": True, "configured": True,
                    "message": f"Connected. The model '{current_app.config['AI_MODEL']}' answered: "
                               f"{reply[:60]}"})


@bp.route("/api/datasets/<int:dataset_id>/insights", methods=["POST"])
@login_required
def api_insights(dataset_id):
    filters = read_filters(request.get_json(silent=True) or {})
    dataset, _, std, kpis, forecast = load_analysis(dataset_id, filters)
    if std.empty:
        abort(400, description="No data matches the current filters.")
    cleaning = (dataset["cleaning_log"] or {}).get("summary")
    facts = build_facts(kpis, forecast, dataset["original_filename"], cleaning)
    result = generate_insights(facts)
    log_history(session["user_id"], dataset_id, "ai_insight",
                f"Insights for {dataset['original_filename']}",
                {"source": result["source"], "insight_count": len(result["insights"])})
    return jsonify(to_jsonable(result))


@bp.route("/api/datasets/<int:dataset_id>/ask", methods=["POST"])
@login_required
def api_ask(dataset_id):
    body = request.get_json(silent=True) or {}
    question = str(body.get("question", "")).strip()
    if len(question) < 3 or len(question) > 500:
        abort(400, description="Please type a question between 3 and 500 characters.")

    filters = read_filters(body)
    dataset, std_all, std, kpis, forecast = load_analysis(dataset_id, filters)
    cleaning = (dataset["cleaning_log"] or {}).get("summary")
    focus = focus_from_question(std_all, question)   # Python calculates the exact slice
    facts = build_facts(kpis, forecast, dataset["original_filename"], cleaning, focus)
    result = answer_question(question, facts)

    execute(
        "INSERT INTO saved_queries (user_id, dataset_id, question, answer, answer_source) "
        "VALUES (%s, %s, %s, %s, %s)",
        (session["user_id"], dataset_id, question, result["answer"], result["source"]),
    )
    return jsonify(to_jsonable(result))
