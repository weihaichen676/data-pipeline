"""Data Pipeline for Market Index Pass/Fail Checks.

Note: Code enhancements and edge-case guards were generated with the assistance
of an AI coding assistant (Google Antigravity) per assessment instructions.
"""

import csv
import os
import yaml
from typing import Any, Dict, List, Optional


def load_config(file_path: str) -> dict:
    """Load and validate the YAML configuration file."""
    # [AI-Generated]: Edge-case guard for missing configuration file
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Configuration file not found: '{file_path}'")

    with open(file_path, "r", encoding="utf-8") as f:
        try:
            config = yaml.safe_load(f)
        except yaml.YAMLError as exc:
            raise ValueError(f"Failed to parse YAML config file: {exc}") from exc

    if not isinstance(config, dict):
        raise ValueError(f"Invalid configuration format in '{file_path}'. Expected a dictionary.")

    return config


def _parse_float(val: Any) -> Optional[float]:
    """Safely parse float values, handling FRED holiday markers ('.'), blanks, and nulls.

    # [AI-Generated]: Defensive helper to prevent ValueError on non-numeric entries
    """
    if val is None:
        return None
    val_str = str(val).strip()
    if not val_str or val_str in (".", "NA", "null", "NaN", "None"):
        return None
    try:
        return float(val_str)
    except (ValueError, TypeError):
        return None


def load_market_data(config: dict) -> Dict[str, List[Dict[str, Any]]]:
    """Load and parse historical market data from CSV files specified in the config."""
    data: Dict[str, List[Dict[str, Any]]] = {}
    data_sources = config.get("data_sources", {})

    for ticker, file_path in data_sources.items():
        data[ticker] = []

        # [AI-Generated]: Edge-case guard for missing data files
        if not os.path.exists(file_path):
            print(f"Warning: Data file for '{ticker}' not found at '{file_path}'. Skipping.")
            continue

        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)

            # [AI-Generated]: Verify required headers exist
            fieldnames = reader.fieldnames or []
            if "observation_date" not in fieldnames or ticker not in fieldnames:
                print(f"Warning: CSV '{file_path}' missing expected columns 'observation_date' or '{ticker}'. Skipping.")
                continue

            for row in reader:
                obs_date = row.get("observation_date", "").strip()
                raw_val = row.get(ticker)
                parsed_val = _parse_float(raw_val)

                # [AI-Generated]: Edge-case guard to filter out missing dates or non-numeric values
                if obs_date and parsed_val is not None:
                    data[ticker].append({
                        "date": obs_date,
                        "val": parsed_val
                    })

        # Ensure historical dates are strictly sorted chronologically
        data[ticker].sort(key=lambda x: x["date"])

    return data


def run_checks(config: dict, data: dict) -> List[List[Any]]:
    """Evaluate day-over-day and week-over-week checks against configured thresholds."""
    output: List[List[Any]] = []
    checks_config = config.get("checks", {})

    for rule, rule_config in checks_config.items():
        if not isinstance(rule_config, dict) or not rule_config.get("enabled", False):
            continue

        if rule == "day_over_day":
            lag = 1
        elif rule == "week_over_week":
            lag = 5  # 5 trading days in a standard market week
        else:
            continue  # ignore unknown rules

        default_threshold = float(rule_config.get("default_threshold_pct", 0.0))
        ticker_overrides = rule_config.get("ticker_overrides") or {}

        for ticker, series in data.items():
            # [AI-Generated]: Edge-case guard for series shorter than comparison lag
            if len(series) <= lag:
                continue

            threshold_pct = ticker_overrides.get(ticker, default_threshold)

            for i in range(lag, len(series)):
                cur_val = series[i]["val"]
                prev_val = series[i - lag]["val"]

                # [AI-Generated]: Edge-case guard against division by zero
                if prev_val == 0:
                    continue

                diff = cur_val - prev_val
                diff_percentage = (diff / prev_val) * 100.0

                if abs(diff_percentage) > threshold_pct:
                    output.append([
                        ticker,
                        rule,
                        series[i]["date"],
                        cur_val,
                        series[i - lag]["date"],
                        prev_val,
                        round(diff, 4),
                        round(diff_percentage, 2),
                        threshold_pct
                    ])

    return output


def export_results(output_path: str, data: List[List[Any]]) -> None:
    """Export check results to the specified CSV output path."""
    headers = [
        "ticker",
        "rule",
        "current_date",
        "current_value",
        "previous_date",
        "previous_value",
        "diff",
        "diff_percentage",
        "threshold_percentage"
    ]

    # [AI-Generated]: Edge-case guard to create parent output directory if missing
    parent_dir = os.path.dirname(output_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(data)


def main():
    config = load_config("config.yaml")
    data = load_market_data(config)
    results = run_checks(config, data)
    output_path = config.get("output", {}).get("file_path", "output/results.csv")
    export_results(output_path, results)


if __name__ == "__main__":
    main()



    