"""Find a dataset's files on disk and load them as DataFrames."""
import pandas as pd

from app.services.column_mapper import is_ready_for_analysis
from app.services.data_loader import read_dataset
from app.utils import user_folder


def raw_path(dataset):
    return user_folder("UPLOAD_FOLDER", dataset["user_id"]) / dataset["stored_filename"]


def cleaned_path(dataset):
    if not dataset["cleaned_filename"]:
        return None
    return user_folder("UPLOAD_FOLDER", dataset["user_id"]) / dataset["cleaned_filename"]


def load_raw_dataframe(dataset):
    return read_dataset(raw_path(dataset), dataset["file_type"])


def load_cleaned_dataframe(dataset):
    return pd.read_csv(cleaned_path(dataset))


def load_standard_frame(dataset):
    """Cleaned data with standard column names (date, revenue, product ...)."""
    from app.services.analytics import build_standard_frame   # imported here: added on Day 6

    return build_standard_frame(load_cleaned_dataframe(dataset), dataset["column_map"])


def analysis_blocker(dataset):
    """Why can't we analyse this dataset yet? Returns a message, or None if ready."""
    if dataset["status"] != "cleaned":
        return "Clean the dataset first (use the 'Clean data' button)."
    if not is_ready_for_analysis(dataset["column_map"]):
        return ("Map a date column and a revenue column (or quantity and unit price) "
                "in the Column mapping section.")
    return None


def delete_dataset_files(dataset):
    """Remove the uploaded file and the cleaned copy from disk."""
    for path in (raw_path(dataset), cleaned_path(dataset)):
        if path is not None and path.exists():
            path.unlink()
