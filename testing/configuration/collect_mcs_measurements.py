import argparse
import csv
import io
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean


def query_influxdb(query):
    """Retrieve measurements from the OCUDU database."""

    result = subprocess.run(
        [
            "docker", "exec", "influxdb",
            "influxdb3", "query",
            "--database", "ocudu",
            "--format", "csv",
            query,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )

    return list(csv.DictReader(io.StringIO(result.stdout)))


def get_ue_measurements():
    """Retrieve recent measurements for the simulated UE."""

    return query_influxdb("""
        SELECT time, rnti, pci, cqi,
               dl_brate, ul_brate,
               dl_mcs, ul_mcs,
               max_dl_mcs, max_ul_mcs,
               max_dl_prbs, max_ul_prbs,
               target_pusch_sinr_db,
               dl_nof_ok, dl_nof_nok,
               ul_nof_ok, ul_nof_nok
        FROM ue
        WHERE time >= now() - INTERVAL '2 minutes'
          AND rnti = '68'
          AND pci = '1'
        ORDER BY time DESC
        LIMIT 5
    """)


def get_cell_measurements():
    """Retrieve recent cell-level PRB utilisation."""

    return query_influxdb("""
        SELECT *
        FROM cell
        WHERE time >= now() - INTERVAL '2 minutes'
          AND pci = 1.0
        ORDER BY time DESC
        LIMIT 5
    """)


def calculate_prb_usage(row):
    """Calculate average PRB usage across the configured TDD slots."""

    dl_prbs = [
        float(row[f"pdsch_prbs_used_per_tdd_slot_idx_{i}"])
        for i in range(7)
    ]

    ul_prbs = [
        float(row[f"pusch_prbs_used_per_tdd_slot_idx_{i}"])
        for i in range(7, 10)
    ]

    return mean(dl_prbs), mean(ul_prbs)


def save_csv(rows, path):
    """Save raw measurements for subsequent analysis."""

    with path.open("x", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Collect OCUDU MCS measurements"
    )
    parser.add_argument("stage", help="Experimental stage name")
    parser.add_argument(
        "--output",
        type=Path,
        default=(
            Path.home() / "experimental-logs"
            / datetime.now(timezone.utc).strftime("%Y-%m-%d")
        ),
    )

    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    ue_rows = get_ue_measurements()
    cell_rows = get_cell_measurements()

    if not ue_rows or not cell_rows:
        raise RuntimeError("Missing UE or cell measurements")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    prefix = f"{args.stage}_{timestamp}"

    save_csv(ue_rows, args.output / f"{prefix}_ue.csv")
    save_csv(cell_rows, args.output / f"{prefix}_cell.csv")

    print(f"\nStage: {args.stage}")
    print(f"UE samples: {len(ue_rows)}")
    print(f"Cell samples: {len(cell_rows)}")

    print("\nUE measurements:")

    for row in ue_rows:
        print(
            f"{row['time']} | "
            f"DL: {float(row['dl_brate']) / 1e6:.2f} Mbps | "
            f"UL: {float(row['ul_brate']) / 1e6:.2f} Mbps | "
            f"DL MCS: {row['dl_mcs']} | "
            f"UL MCS: {row['ul_mcs']} | "
            f"Max DL MCS: {row['max_dl_mcs']} | "
            f"Max UL MCS: {row['max_ul_mcs']} | "
            f"Max DL PRBs: {row['max_dl_prbs']} | "
            f"Max UL PRBs: {row['max_ul_prbs']}"
        )

    print("\nCell PRB usage:")

    for row in cell_rows:
        dl, ul = calculate_prb_usage(row)

        print(
            f"{row['time']} | "
            f"Mean DL PRBs: {dl:.2f} | "
            f"Mean UL PRBs: {ul:.2f}"
        )

    print(f"\nMeasurements saved to {args.output}")