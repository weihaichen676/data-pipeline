# data-pipeline

A simple script that checks stock index data for big price jumps (Day-over-Day and Week-over-Week) and writes breaches to a CSV.

## Requirements
- Python 3.9+
- [uv](https://docs.astral.sh/uv/)

## Install & Run

```bash
# install dependencies
uv sync

# run the pipeline
uv run data-pipeline
```

Outputs results to `output/results.csv`.

## Running Tests

Run the unit test suite and verify code coverage:

```bash
# Run tests with coverage report
uv run pytest --cov=src/data_pipeline --cov-report=term-missing
```


## Configuration
Edit `config.yaml` to change thresholds or add ticker overrides:

```yaml
data_sources:
  SP500: "data/SP500.csv"
  DJCA: "data/DJCA.csv"
  DJTA: "data/DJTA.csv"
  DJUA: "data/DJUA.csv"

output:
  file_path: "output/results.csv"

checks:
  day_over_day:
    enabled: true
    default_threshold_pct: 1.0
    ticker_overrides:
      SP500: 1.5

  week_over_week:
    enabled: true
    default_threshold_pct: 5.0
    ticker_overrides: {}
```