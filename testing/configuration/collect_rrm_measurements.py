import argparse
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from collect_mcs_measurements import (
    query_influxdb,
    calculate_prb_usage,
    save_csv,
)


def parse_timestamp(value):
    """Convert an InfluxDB timestamp to UTC."""

    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    return timestamp.astimezone(timezone.utc)


def get_measurements():
    """Retrieve recent UE and cell measurements."""

    ue_rows = query_influxdb("""
        SELECT time, rnti, pci, cqi,
               dl_brate, ul_brate,
               dl_mcs, ul_mcs,
               max_dl_mcs, max_ul_mcs,
               max_dl_prbs, max_ul_prbs,
               target_pusch_sinr_db,
               dl_nof_ok, dl_nof_nok,
               ul_nof_ok, ul_nof_nok
        FROM ue
        WHERE time >= now() - INTERVAL '5 minutes'
          AND rnti = '68'
          AND pci = '1'
        ORDER BY time DESC
        LIMIT 30
    """)

    cell_rows = query_influxdb("""
        SELECT *
        FROM cell
        WHERE time >= now() - INTERVAL '5 minutes'
          AND pci = 1.0
        ORDER BY time DESC
        LIMIT 30
    """)

    return ue_rows, cell_rows


def collect_fresh_measurements(samples, timeout):
    """Collect matching UE and cell measurements after starting."""

    start = datetime.now(timezone.utc)
    deadline = time.monotonic() + timeout

    ue_data = {}
    cell_data = {}

    print(f"Collection started: {start.isoformat()}")
    print(f"Required samples: {samples}")
    print("Discarding first fresh measurement.")

    while time.monotonic() < deadline:
        ue_rows, cell_rows = get_measurements()

        for row in ue_rows:
            timestamp = parse_timestamp(row["time"])

            if timestamp > start and float(row["pci"]) == 1:
                ue_data[timestamp] = row

        for row in cell_rows:
            timestamp = parse_timestamp(row["time"])

            if timestamp > start:
                cell_data[timestamp] = row

        matched = sorted(ue_data.keys() & cell_data.keys())

        print(
            f"Fresh matched measurements: "
            f"{len(matched)}/{samples + 1}",
            flush=True,
        )

        if len(matched) >= samples + 1:
            selected = matched[1:samples + 1]

            return (
                [ue_data[t] for t in selected],
                [cell_data[t] for t in selected],
            )

        time.sleep(5)

    raise TimeoutError("Insufficient fresh matched measurements")


def summarise(ue_rows, cell_rows, stage, ratio):

    prbs = [calculate_prb_usage(row) for row in cell_rows]

    def average(field):
        return round(mean(float(row[field]) for row in ue_rows), 2)

    return {
        "stage": stage,
        "requested_max_ratio": ratio,
        "calculated_prb_ceiling": (51 * ratio) // 100,
        "samples": len(ue_rows),
        "first_timestamp": ue_rows[0]["time"],
        "last_timestamp": ue_rows[-1]["time"],
        "avg_dl_mbps": round(average("dl_brate") / 1e6, 2),
        "avg_ul_mbps": round(average("ul_brate") / 1e6, 2),
        "avg_dl_prbs": round(mean(p[0] for p in prbs), 2),
        "avg_ul_prbs": round(mean(p[1] for p in prbs), 2),
        "avg_dl_mcs": average("dl_mcs"),
        "avg_ul_mcs": average("ul_mcs"),
        "avg_cqi": average("cqi"),
        "avg_max_dl_prbs": average("max_dl_prbs"),
        "avg_max_ul_prbs": average("max_ul_prbs"),
        "avg_max_dl_mcs": average("max_dl_mcs"),
        "avg_max_ul_mcs": average("max_ul_mcs"),
        "avg_dl_nok": average("dl_nof_nok"),
        "avg_ul_nok": average("ul_nof_nok"),
        "avg_error_indications": round(
            mean(float(r["error_indication_count"]) for r in cell_rows),
            2,
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Collect fresh OCUDU RRM measurements"
    )

    parser.add_argument("stage")
    parser.add_argument("--ratio", type=int, required=True)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument(
        "--output",
        type=Path,
        default=(
            Path.home() / "experimental-logs"
            / datetime.now(timezone.utc).strftime("%Y-%m-%d")
        ),
    )

    args = parser.parse_args()

    if not 1 <= args.ratio <= 100:
        parser.error("Ratio must be between 1 and 100")

    if args.samples < 1 or args.timeout < 1:
        parser.error("Samples and timeout must be positive")

    if not args.stage.replace("_", "").replace("-", "").isalnum():
        parser.error("Invalid stage name")

    args.output.mkdir(parents=True, exist_ok=True)

    ue_rows, cell_rows = collect_fresh_measurements(
        args.samples,
        args.timeout,
    )

    summary = summarise(
        ue_rows,
        cell_rows,
        args.stage,
        args.ratio,
    )

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    prefix = f"{args.stage}_{timestamp}"

    save_csv(ue_rows, args.output / f"{prefix}_ue.csv")
    save_csv(cell_rows, args.output / f"{prefix}_cell.csv")
    save_csv([summary], args.output / f"{prefix}_summary.csv")

    print("\nExperimental results:")

    for key, value in summary.items():
        print(f"{key}: {value}")

    print(f"\nMeasurements saved to {args.output}")
