"""Upload, inspect, map, clean and delete datasets."""
import json
import uuid

from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, session, url_for)

from app.db import execute, query_all
from app.services.cleaning import clean_dataframe, quality_report
from app.services.column_mapper import FIELD_LABELS, FIELDS, detect_column_map
from app.services.data_loader import read_dataset, save_upload, validate_dataframe
from app.services.dataset_service import (analysis_blocker, cleaned_path,
                                          delete_dataset_files, load_cleaned_dataframe,
                                          load_raw_dataframe)
from app.utils import (get_owned_dataset, log_history, login_required, set_active_dataset,
                       to_jsonable, user_folder)

bp = Blueprint("datasets", __name__)


@bp.route("/datasets")
@login_required
def list_datasets():
    rows = query_all(
        "SELECT id, original_filename, file_type, row_count, column_count, status, "
        "uploaded_at FROM datasets WHERE user_id = %s ORDER BY uploaded_at DESC, id DESC",
        (session["user_id"],),
    )
    return render_template("datasets/list.html", datasets=rows)


@bp.route("/datasets/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "GET":
        limit_mb = current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return render_template("datasets/upload.html", max_upload_mb=limit_mb)

    file = request.files.get("file")
    if file is None or not file.filename:
        flash("Please choose a file first.", "danger")
        return redirect(url_for("datasets.upload"))

    folder = user_folder("UPLOAD_FOLDER", session["user_id"])
    try:
        stored_name, extension, size, display_name = save_upload(
            file, folder, current_app.config["ALLOWED_EXTENSIONS"]
        )
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(url_for("datasets.upload"))

    path = folder / stored_name
    try:
        df = read_dataset(path, extension)           # the real validation: can Pandas read it?
    except Exception:                                # bad CSV, fake .xlsx, empty file ...
        current_app.logger.exception("Could not read uploaded file")
        path.unlink(missing_ok=True)
        flash("We could not read that file. Is it a valid CSV or Excel (.xlsx) file?", "danger")
        return redirect(url_for("datasets.upload"))

    problems = validate_dataframe(df, current_app.config["MAX_ROWS"])
    if problems:
        path.unlink(missing_ok=True)
        for problem in problems:
            flash(problem, "danger")
        return redirect(url_for("datasets.upload"))

    column_map = detect_column_map(list(df.columns))
    dataset_id = execute(
        "INSERT INTO datasets (user_id, original_filename, stored_filename, file_type, "
        "file_size_bytes, row_count, column_count, status, column_map) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, 'uploaded', %s)",
        (session["user_id"], display_name, stored_name, extension, size,
         int(df.shape[0]), int(df.shape[1]), json.dumps(column_map)),
    )
    log_history(session["user_id"], dataset_id, "upload", f"Uploaded {display_name}",
                {"rows": int(df.shape[0]), "columns": int(df.shape[1])})
    flash("File uploaded. Check the data quality report below.", "success")
    return redirect(url_for("datasets.quality", dataset_id=dataset_id))


@bp.route("/datasets/<int:dataset_id>")
@login_required
def detail(dataset_id):
    return redirect(url_for("datasets.quality", dataset_id=dataset_id))


@bp.route("/datasets/<int:dataset_id>/quality")
@login_required
def quality(dataset_id):
    dataset = get_owned_dataset(dataset_id)
    set_active_dataset(dataset_id)
    dayfirst = current_app.config["DATE_DAYFIRST"]

    raw_df = load_raw_dataframe(dataset)
    raw_quality = quality_report(raw_df, dataset["column_map"], dayfirst)
    preview = raw_df.head(10).astype(object).where(raw_df.head(10).notna(), "")

    clean_quality = None
    if dataset["status"] == "cleaned":
        clean_quality = quality_report(load_cleaned_dataframe(dataset),
                                       dataset["column_map"], dayfirst)

    return render_template(
        "datasets/quality.html",
        dataset=dataset,
        quality=raw_quality,
        clean_quality=clean_quality,
        columns=list(raw_df.columns),
        preview_rows=preview.values.tolist(),
        fields=[(field, FIELD_LABELS[field]) for field in FIELDS],
        blocker=analysis_blocker(dataset),
    )


@bp.route("/datasets/<int:dataset_id>/mapping", methods=["POST"])
@login_required
def save_mapping(dataset_id):
    dataset = get_owned_dataset(dataset_id)
    valid_columns = set(load_raw_dataframe(dataset).columns)

    new_map = {}
    for field in FIELDS:
        value = request.form.get(field, "").strip()
        if value and value not in valid_columns:        # never trust form values
            abort(400, description="Unknown column selected.")
        new_map[field] = value or None

    if dataset["cleaned_filename"]:                     # old cleaned file used the old mapping
        old = cleaned_path(dataset)
        if old is not None and old.exists():
            old.unlink()
    execute(
        "UPDATE datasets SET column_map = %s, status = 'uploaded', cleaned_filename = NULL, "
        "cleaning_log = NULL WHERE id = %s AND user_id = %s",
        (json.dumps(new_map), dataset_id, session["user_id"]),
    )
    flash("Column mapping saved. Please clean the data again.", "success")
    return redirect(url_for("datasets.quality", dataset_id=dataset_id))


@bp.route("/datasets/<int:dataset_id>/clean", methods=["POST"])
@login_required
def clean(dataset_id):
    dataset = get_owned_dataset(dataset_id)
    raw_df = load_raw_dataframe(dataset)
    cleaned_df, steps, summary = clean_dataframe(
        raw_df, dataset["column_map"], current_app.config["DATE_DAYFIRST"]
    )
    if cleaned_df.empty:
        flash("Cleaning removed every row. Check the column mapping (date and revenue).",
              "danger")
        return redirect(url_for("datasets.quality", dataset_id=dataset_id))

    old = cleaned_path(dataset)
    if old is not None and old.exists():
        old.unlink()
    cleaned_name = f"{uuid.uuid4().hex}_clean.csv"
    cleaned_df.to_csv(user_folder("UPLOAD_FOLDER", session["user_id"]) / cleaned_name,
                      index=False)

    execute(
        "UPDATE datasets SET cleaned_filename = %s, status = 'cleaned', cleaning_log = %s "
        "WHERE id = %s AND user_id = %s",
        (cleaned_name, json.dumps(to_jsonable({"summary": summary, "steps": steps})),
         dataset_id, session["user_id"]),
    )
    log_history(session["user_id"], dataset_id, "cleaning",
                f"Cleaned {dataset['original_filename']}", summary)
    flash("Data cleaned successfully.", "success")
    return redirect(url_for("datasets.quality", dataset_id=dataset_id))


@bp.route("/datasets/<int:dataset_id>/delete", methods=["POST"])
@login_required
def delete(dataset_id):
    dataset = get_owned_dataset(dataset_id)
    report_rows = query_all(
        "SELECT stored_filename FROM reports WHERE dataset_id = %s AND user_id = %s",
        (dataset_id, session["user_id"]),
    )
    report_folder = user_folder("REPORT_FOLDER", session["user_id"])
    for row in report_rows:
        (report_folder / row["stored_filename"]).unlink(missing_ok=True)
    delete_dataset_files(dataset)
    # history, reports and saved questions are removed by ON DELETE CASCADE
    execute("DELETE FROM datasets WHERE id = %s AND user_id = %s",
            (dataset_id, session["user_id"]))
    flash("Dataset deleted.", "info")
    return redirect(url_for("datasets.list_datasets"))
