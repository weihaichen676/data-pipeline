import yaml
import csv

def load_config(file_path:str) ->dict:
    with open(file_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    return config

def load_market_data(config: dict):
    data = {}
    for ticker, file_path in config['data_sources'].items():
        data[ticker] = []
        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row[ticker]:
                    data[ticker].append({
                        "date": row['observation_date'],
                        "val": row[ticker]
                    })
        data[ticker].sort(key=lambda x:x['date'])
    return data

def run_checks(config: dict, data: dict):
    output = []
    for rule, rule_config in config['checks'].items():
        if not rule_config['enabled']:
            continue
        if rule == 'day_over_day':
            lag = 1
        elif rule == 'week_over_week':
            lag = 5
        else:
            continue # ignore unknown rules
        for ticker, info in data.items():
            for i in range(lag, len(info)):
                cur_val = float(info[i]['val'])
                prev_val = float(info[i-lag]['val'])
                diff = cur_val - prev_val
                diff_percentage = (diff/prev_val)*100
                threshold_pct = rule_config['default_threshold_pct']
                override = rule_config['ticker_overrides'] or {}
                if override.get(ticker):
                    threshold_pct = override[ticker]
                if abs(diff_percentage) > threshold_pct:
                    output.append([ticker, rule, info[i]['date'], cur_val, info[i-lag]['date'], prev_val, round(diff, 4), round(diff_percentage, 2), threshold_pct])
        
    return output

def export_results(output_path: str, data: list[list]):

    headers = [
        'ticker',
        'rule',
        'current_date',
        'current_value',
        'previous_date',
        'previous_value',
        'diff',
        'diff_percentage',
        'threshold_percentage'
    ]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(data)

def main():
    config = load_config("config.yaml")
    data = load_market_data(config)
    results = run_checks(config, data)
    export_results(config['output']['file_path'], results)

if __name__ == "__main__":
    main()


    