import os
import json
import pandas as pd
from datetime import datetime,timedelta


# -------------------------------------------------
# Era-wise current window definition (FIXED)
# -------------------------------------------------
ERA_CURRENT_WINDOWS = {  
    "era1": {
        "start": "2025-11-07 03:20:19",
        "end":   "2025-11-09 03:20:19"
    },
    "era2": {
        "start": "2025-11-04 20:21:50",
        "end":   "2025-11-06 03:20:19"
    },
    "era3": {
        "start": "2025-10-15 11:15:42",
        "end":   "2025-10-17 11:15:42"
    }
}


def derive_status_from_coverage(coverage_hms, threshold_hours=4):
    """
    Derives status based on current window coverage time.
    Status is 'current_data_available' only if coverage > threshold_hours.
    """
    # Convert HH:MM:SS → total seconds
    h, m, s = map(int, coverage_hms.split(":"))
    total_seconds = h * 3600 + m * 60 + s
    threshold_seconds = threshold_hours * 3600
    if total_seconds > threshold_seconds:
        return "current_data_available"
    return "no_current_data"


def calculate_current_window_coverage_hms(
    max_timestamp_str,
    current_start_str,
    current_end_str
):
    """
    Calculates how much of the current window is covered by data
    and returns duration in HH:MM:SS format.
    """

    max_ts = pd.to_datetime(max_timestamp_str)
    cur_start = pd.to_datetime(current_start_str)
    cur_end = pd.to_datetime(current_end_str)

    # No coverage
    if max_ts < cur_start:
        duration = timedelta(seconds=0)

    # Full coverage
    elif max_ts >= cur_end:
        duration = cur_end - cur_start

    # Partial coverage
    else:
        duration = max_ts - cur_start

    total_seconds = int(duration.total_seconds())

    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def extract_min_max_from_csv(file_path):
    """
    Reads a single CSV file and extracts:
    - min & max timestamp
    - min & max equatorial_phase
    """

    df = pd.read_csv(file_path)

    # Ensure correct types
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    norad_id = int(df["norad_id"].iloc[0])

    result = {
        "norad_id": norad_id,
        "equatorial_phase": [
            round(float(df["equatorial_phase"].min()),2),
            round(float(df["equatorial_phase"].max()),2)
        ],
        "timestamp": [
            df["timestamp"].min().strftime("%Y-%m-%d %H:%M:%S"),
            df["timestamp"].max().strftime("%Y-%m-%d %H:%M:%S")
        ]
    }

    return result



def process_data_folder(data_folder, output_json):
    all_results = []

    for era_folder in sorted(os.listdir(data_folder)):
        era_path = os.path.join(data_folder, era_folder)

        if not os.path.isdir(era_path):
            continue

        current_window = ERA_CURRENT_WINDOWS.get(era_folder)
        if current_window is None:
            raise ValueError(f"No current window defined for {era_folder}")

        for file in sorted(os.listdir(era_path)):
            if not file.endswith(".csv"):
                continue

            file_path = os.path.join(era_path, file)

            # ✅ record is created HERE
            record = extract_min_max_from_csv(file_path)

            # ✅ NOW it is safe to access record
            max_ts = record["timestamp"][1]

            coverage_hours = calculate_current_window_coverage_hms(
                max_timestamp_str=max_ts,
                current_start_str=current_window["start"],
                current_end_str=current_window["end"]
            )

            coverage_hms = calculate_current_window_coverage_hms(
                max_timestamp_str=max_ts,
                current_start_str=current_window["start"],
                current_end_str=current_window["end"]
            )

            status = derive_status_from_coverage(coverage_hms)
            record["era"] = era_folder
            record["current_window"] = current_window
            record["current_window_coverage_hours"] = coverage_hours
            # record["current_window_coverage"] = coverage_hms
            record["status"] = status


            all_results.append(record)

    with open(output_json, "w") as f:
        json.dump(all_results, f, indent=4)

    print(f"JSON created successfully → {output_json}")


    


def extract_records_with_current_data(input_json_path):
    """
    Reads a JSON file and returns only records
    where current data is available.
    """

    with open(input_json_path, "r") as f:
        data = json.load(f)

    filtered_data = [
        record for record in data
        if record.get("status") == "current_data_available"
    ]

    return filtered_data


def save_filtered_json(filtered_data, output_json_path):
    """
    Saves filtered records into a new JSON file.
    """

    with open(output_json_path, "w") as f:
        json.dump(filtered_data, f, indent=4)

    print(f"Filtered JSON saved → {output_json_path}")



if __name__ == "__main__":
    DATA_FOLDER = r"D:\Downloads\assignment_data\data"
    OUTPUT_JSON = r"D:\Downloads\assignment_data\Task\era_min_max_summary.json"

    process_data_folder(DATA_FOLDER, OUTPUT_JSON)

    FINAL_OUTPUT_JSON = r"D:\Downloads\assignment_data\Task\current_data_only.json"
    current_data_records = extract_records_with_current_data(OUTPUT_JSON)
    save_filtered_json(current_data_records, FINAL_OUTPUT_JSON)
