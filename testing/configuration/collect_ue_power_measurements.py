import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from collect_mcs_measurements import query_influxdb, save_csv


def get_ue_measurements():
    """Retrieve recent UE power control measurements."""

    return query_influxdb("""
        SELECT time, rnti, pci,
               target_pusch_sinr_db,
               max_dl_prbs, max_ul_prbs,
               max_dl_mcs, max_ul_mcs,
               dl_mcs, ul_mcs, cqi,
               dl_brate, ul_brate
        FROM ue
        WHERE time >= now() - INTERVAL '2 minutes'
          AND rnti = '68'
          AND pci = '1'
        ORDER BY time DESC
        LIMIT 12
    """)


def collect_measurements(stage, expected_target, after, samples=5):
    """Collect fresh measurements after a configuration change."""

    output = Path.home() / "experimental-logs" / after.strftime("%Y-%m-%d")
    output.mkdir(parents=True, exist_ok=True)

    deadline = time.monotonic() + 120
    collected = {}

    print(f"\nCollecting measurements: {stage}", flush=True)

    while len(collected) < samples:
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Only collected {len(collected)} fresh matching measurements"
            )

        for row in reversed(get_ue_measurements()):
            timestamp = datetime.fromisoformat(row["time"])

            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)

            if timestamp <= after or timestamp in collected:
                continue

            if not row["target_pusch_sinr_db"]:
                continue

            if float(row["target_pusch_sinr_db"]) != expected_target:
                continue

            collected[timestamp] = row

            print(
                f"{len(collected)}/{samples} | "
                f"{row['time']} | "
                f"Target: {row['target_pusch_sinr_db']} dB | "
                f"DL: {float(row['dl_brate']) / 1e6:.2f} Mbps | "
                f"UL: {float(row['ul_brate']) / 1e6:.2f} Mbps",
                flush=True,
            )

            if len(collected) == samples:
                break

        if len(collected) < samples:
            time.sleep(3)

    rows = list(collected.values())

    stamp = after.strftime("%Y%m%dT%H%M%S%fZ")
    path = output / f"ue_power_{stage}_{stamp}.csv"

    save_csv(rows, path)

    for row in rows:
        for field, expected in {
            "max_dl_prbs": 275,
            "max_ul_prbs": 275,
            "max_dl_mcs": 28,
            "max_ul_mcs": 28,
        }.items():
            if float(row[field]) != expected:
                raise RuntimeError(f"Unexpected {field}: {row[field]}")

    print(f"Average DL: {mean(float(r['dl_brate']) for r in rows) / 1e6:.2f} Mbps")
    print(f"Average UL: {mean(float(r['ul_brate']) for r in rows) / 1e6:.2f} Mbps")
    print("PRB and MCS limits unchanged.")
    print(f"Saved to {path}")

    return rows
