"""Unit tests for data_pipeline package.

Note: This test suite was generated with the assistance of an AI coding assistant
(Google Antigravity) per assessment instructions.

Covers edge cases, configuration parsing, data ingestion, check logic,
result exporting, and CLI entry point with >= 95% code coverage.
"""


import csv
import os
import pytest
from unittest.mock import patch

from data_pipeline import (
    _parse_float,
    load_config,
    load_market_data,
    run_checks,
    export_results,
    main,
)


class TestParseFloat:
    """Tests for defensive float parsing helper."""

    def test_valid_numbers(self):
        assert _parse_float("123.45") == 123.45
        assert _parse_float("100") == 100.0
        assert _parse_float("-50.25") == -50.25
        assert _parse_float(42) == 42.0

    def test_fred_and_null_markers(self):
        assert _parse_float(".") is None
        assert _parse_float("") is None
        assert _parse_float("   ") is None
        assert _parse_float("NA") is None
        assert _parse_float("null") is None
        assert _parse_float("NaN") is None
        assert _parse_float("None") is None
        assert _parse_float(None) is None

    def test_invalid_strings(self):
        assert _parse_float("not_a_number") is None
        assert _parse_float("12.34.56") is None


class TestLoadConfig:
    """Tests for loading and validating configuration files."""

    def test_valid_config(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("data_sources:\n  SP500: data/SP500.csv\n", encoding="utf-8")
        config = load_config(str(config_file))
        assert isinstance(config, dict)
        assert config["data_sources"]["SP500"] == "data/SP500.csv"

    def test_file_not_found(self, tmp_path):
        missing_file = tmp_path / "does_not_exist.yaml"
        with pytest.raises(FileNotFoundError, match="Configuration file not found"):
            load_config(str(missing_file))

    def test_invalid_yaml_syntax(self, tmp_path):
        bad_yaml = tmp_path / "bad.yaml"
        bad_yaml.write_text("key: [unclosed list", encoding="utf-8")
        with pytest.raises(ValueError, match="Failed to parse YAML"):
            load_config(str(bad_yaml))

    def test_non_dict_yaml(self, tmp_path):
        list_yaml = tmp_path / "list.yaml"
        list_yaml.write_text("- item1\n- item2\n", encoding="utf-8")
        with pytest.raises(ValueError, match="Invalid configuration format"):
            load_config(str(list_yaml))


class TestLoadMarketData:
    """Tests for market data CSV ingestion."""

    def test_successful_load_and_sorting(self, tmp_path):
        csv_file = tmp_path / "TEST.csv"
        # Write rows in unsorted order with valid, invalid, and holiday markers
        csv_content = (
            "observation_date,TEST\n"
            "2023-01-03,105.0\n"
            "2023-01-01,100.0\n"
            "2023-01-02,.\n"  # FRED holiday marker
            "2023-01-04,invalid\n"
            "2023-01-05,110.0\n"
        )
        csv_file.write_text(csv_content, encoding="utf-8")

        config = {"data_sources": {"TEST": str(csv_file)}}
        data = load_market_data(config)

        assert "TEST" in data
        assert len(data["TEST"]) == 3
        # Should be sorted chronologically
        assert [d["date"] for d in data["TEST"]] == ["2023-01-01", "2023-01-03", "2023-01-05"]
        assert [d["val"] for d in data["TEST"]] == [100.0, 105.0, 110.0]

    def test_missing_data_file(self, tmp_path, capsys):
        missing_csv = str(tmp_path / "missing.csv")
        config = {"data_sources": {"MISSING": missing_csv}}
        data = load_market_data(config)
        assert data["MISSING"] == []
        captured = capsys.readouterr()
        assert "Warning: Data file for 'MISSING' not found" in captured.out

    def test_missing_required_headers(self, tmp_path, capsys):
        csv_file = tmp_path / "bad_headers.csv"
        csv_file.write_text("Date,Value\n2023-01-01,100\n", encoding="utf-8")
        config = {"data_sources": {"SP500": str(csv_file)}}
        data = load_market_data(config)
        assert data["SP500"] == []
        captured = capsys.readouterr()
        assert "missing expected columns" in captured.out


class TestRunChecks:
    """Tests for day-over-day, week-over-week, and threshold override checks."""

    def test_day_over_day_breach(self):
        config = {
            "checks": {
                "day_over_day": {
                    "enabled": True,
                    "default_threshold_pct": 1.0,
                    "ticker_overrides": {},
                }
            }
        }
        data = {
            "SP500": [
                {"date": "2023-01-01", "val": 100.0},
                {"date": "2023-01-02", "val": 102.0},  # +2% (Breach > 1.0%)
                {"date": "2023-01-03", "val": 102.5},  # +0.49% (Pass)
            ]
        }
        results = run_checks(config, data)
        assert len(results) == 1
        breach = results[0]
        assert breach[0] == "SP500"
        assert breach[1] == "day_over_day"
        assert breach[2] == "2023-01-02"
        assert breach[3] == 102.0
        assert breach[4] == "2023-01-01"
        assert breach[5] == 100.0
        assert breach[6] == 2.0
        assert breach[7] == 2.0
        assert breach[8] == 1.0

    def test_ticker_override_threshold(self):
        config = {
            "checks": {
                "day_over_day": {
                    "enabled": True,
                    "default_threshold_pct": 1.0,
                    "ticker_overrides": {"SP500": 3.0},
                }
            }
        }
        data = {
            "SP500": [
                {"date": "2023-01-01", "val": 100.0},
                {"date": "2023-01-02", "val": 102.0},  # +2% (Passes since override is 3.0%)
            ]
        }
        results = run_checks(config, data)
        assert len(results) == 0

    def test_week_over_week_check(self):
        config = {
            "checks": {
                "week_over_week": {
                    "enabled": True,
                    "default_threshold_pct": 5.0,
                    "ticker_overrides": None,
                }
            }
        }
        # 6 trading days, 5-day lag
        data = {
            "DJCA": [
                {"date": "2023-01-01", "val": 100.0},
                {"date": "2023-01-02", "val": 101.0},
                {"date": "2023-01-03", "val": 102.0},
                {"date": "2023-01-04", "val": 103.0},
                {"date": "2023-01-05", "val": 104.0},
                {"date": "2023-01-06", "val": 108.0},  # (108-100)/100 = 8% breach
            ]
        }
        results = run_checks(config, data)
        assert len(results) == 1
        assert results[0][1] == "week_over_week"
        assert results[0][7] == 8.0

    def test_disabled_check_and_unknown_rules(self):
        config = {
            "checks": {
                "day_over_day": {"enabled": False, "default_threshold_pct": 1.0},
                "unsupported_custom_rule": {"enabled": True, "default_threshold_pct": 10.0},
                "malformed_rule": "not_a_dict",
            }
        }
        data = {
            "SP500": [
                {"date": "2023-01-01", "val": 100.0},
                {"date": "2023-01-02", "val": 200.0},
            ]
        }
        results = run_checks(config, data)
        assert len(results) == 0


    def test_insufficient_data_and_zero_division_guard(self):
        config = {
            "checks": {
                "day_over_day": {"enabled": True, "default_threshold_pct": 1.0}
            }
        }
        data = {
            "SHORT": [{"date": "2023-01-01", "val": 100.0}],  # length 1 <= lag 1
            "ZERO_PREV": [
                {"date": "2023-01-01", "val": 0.0},
                {"date": "2023-01-02", "val": 10.0},  # prev_val == 0
            ],
        }
        results = run_checks(config, data)
        assert len(results) == 0


class TestExportResults:
    """Tests for CSV result exporting."""

    def test_export_creates_file_and_parent_dirs(self, tmp_path):
        output_file = tmp_path / "nested" / "dir" / "results.csv"
        sample_data = [
            ["SP500", "day_over_day", "2023-01-02", 102.0, "2023-01-01", 100.0, 2.0, 2.0, 1.0]
        ]
        export_results(str(output_file), sample_data)

        assert os.path.exists(output_file)
        with open(output_file, "r", encoding="utf-8") as f:
            reader = list(csv.reader(f))
            assert len(reader) == 2
            assert reader[0][0] == "ticker"
            assert reader[1] == ["SP500", "day_over_day", "2023-01-02", "102.0", "2023-01-01", "100.0", "2.0", "2.0", "1.0"]


    def test_main_execution(self, tmp_path, monkeypatch):
        csv_file = tmp_path / "SP500.csv"
        csv_file.write_text("observation_date,SP500\n2023-01-01,100.0\n2023-01-02,105.0\n", encoding="utf-8")

        output_file = tmp_path / "output" / "results.csv"

        config_file = tmp_path / "config.yaml"
        config_content = (
            f"data_sources:\n"
            f"  SP500: '{csv_file}'\n"
            f"output:\n"
            f"  file_path: '{output_file}'\n"
            f"checks:\n"
            f"  day_over_day:\n"
            f"    enabled: true\n"
            f"    default_threshold_pct: 1.0\n"
        )
        config_file.write_text(config_content, encoding="utf-8")

        monkeypatch.chdir(tmp_path)
        main()

        assert os.path.exists(output_file)




