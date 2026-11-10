"""Download hourly day-ahead prices for the DE-LU bidding zone.

Source: Energy-Charts API (Fraunhofer ISE), which redistributes
Bundesnetzagentur | SMARD.de data under CC BY 4.0.

Run:
    python src/fetch_prices.py
"""

import json
import ssl
import subprocess
import time
import urllib.request
from pathlib import Path

import pandas as pd

API = "https://api.energy-charts.info/price?bzn=DE-LU&start={y}-01-01&end={y}-12-31"
DATA = Path(__file__).parent.parent / "data"
YEARS = range(2019, 2026)


def _get_json(url: str) -> dict:
    """Fetch JSON; fall back to curl where Python has no root certificates."""
    try:
        import certifi

        ctx = ssl.create_default_context(cafile=certifi.where())
        with urllib.request.urlopen(url, timeout=60, context=ctx) as resp:
            return json.load(resp)
    except Exception:
        out = subprocess.run(["curl", "-s", "-m", "60", url], capture_output=True, check=True)
        return json.loads(out.stdout)


def fetch_year(year: int, retries: int = 6) -> pd.DataFrame:
    for attempt in range(retries):
        try:
            payload = _get_json(API.format(y=year))
            break
        except Exception:
            # The public API rate-limits; back off and try again.
            time.sleep(20 * (attempt + 1))
    else:
        raise RuntimeError(f"could not download {year}")
    ts = pd.to_datetime(payload["unix_seconds"], unit="s", utc=True)
    df = pd.DataFrame({"price_eur_mwh": payload["price"]}, index=ts)
    df.index.name = "time_utc"
    return df.dropna()


def main() -> None:
    DATA.mkdir(exist_ok=True)
    for year in YEARS:
        out = DATA / f"day_ahead_DE-LU_{year}.csv"
        if out.exists():
            print(f"{year}: already on disk")
            continue
        df = fetch_year(year)
        time.sleep(3)
        df.to_csv(out)
        step = df.index.to_series().diff().dt.total_seconds().div(60).value_counts()
        print(f"{year}: {len(df)} rows, resolutions (min): {dict(step.head(3))}")


if __name__ == "__main__":
    main()
