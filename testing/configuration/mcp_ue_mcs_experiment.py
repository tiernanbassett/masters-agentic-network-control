"""End-to-end AI-NNC MCP UE MCS configuration experiment."""

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from collect_mcs_measurements import (
    get_ue_measurements,
    get_cell_measurements,
    calculate_prb_usage,
    save_csv,
)
from runtime_ue_mcs_limits import set_ue_mcs_limits


RNTI = 68
NODE_ID = 10
BASELINE_DL = 28
RESTRICTED_DL = 18


def now():
    return datetime.now(timezone.utc)


def call_mcp(limit):
    payload = {
        "name": "SrsranConfig_set_ue_mcs_limits",
        "arguments": {
            "node_id": NODE_ID,
            "rnti": RNTI,
            "max_dl_mcs": limit,
        },
    }

    client = """
import json
import sys
from urllib.request import Request, urlopen

request = Request(
    "http://127.0.0.1:8000/mcp/tools/call",
    data=sys.stdin.buffer.read(),
    headers={"Content-Type": "application/json"},
    method="POST",
)

with urlopen(request, timeout=10) as response:
    print(json.dumps(json.load(response)))
"""

    print(f"\nSubmitting MCP DL MCS limit: {limit}", flush=True)

    result = subprocess.run(
        ["docker", "exec", "-i", "srsran_config",
         "python3", "-c", client],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )

    response = json.loads(result.stdout)
    print(json.dumps(response, indent=4))

    if response.get("success") is not True:
        raise RuntimeError(f"MCP invocation failed: {response}")

    if response.get("result", {}).get("status") != "sent":
        raise RuntimeError(f"Command not submitted: {response}")

    return response


def measurement_time(row):
    timestamp = datetime.fromisoformat(
        row["time"].replace("Z", "+00:00")
    )

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    return timestamp


def verify_row(row, expected_dl):
    expected = {
        "rnti": RNTI,
        "pci": 1,
        "max_dl_prbs": 275,
        "max_ul_prbs": 275,
        "max_dl_mcs": expected_dl,
        "max_ul_mcs": 28,
        "target_pusch_sinr_db": 10,
    }

    return all(
        float(row[field]) == value
        for field, value in expected.items()
    )


def wait_for_configuration(expected_dl, after, timeout=45):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        rows = get_ue_measurements()

        if rows:
            latest = rows[0]

            if (
                measurement_time(latest) > after
                and verify_row(latest, expected_dl)
            ):
                print(
                    f"Verified DL limit {expected_dl} "
                    f"at {latest['time']}",
                    flush=True,
                )
                return latest

        time.sleep(3)

    raise TimeoutError(
        f"Configuration {expected_dl} was not verified"
    )


def collect_stage(stage, expected_dl, output):
    print(f"\nCollecting {stage} measurements...", flush=True)

    start = now()
    deadline = time.monotonic() + 100

    while time.monotonic() < deadline:
        ue_rows = get_ue_measurements()
        cell_rows = get_cell_measurements()

        if (
            len(ue_rows) == 5
            and len(cell_rows) == 5
            and len({row["time"] for row in ue_rows}) == 5
            and len({row["time"] for row in cell_rows}) == 5
            and all(measurement_time(row) > start for row in ue_rows)
            and all(measurement_time(row) > start for row in cell_rows)
        ):
            break

        time.sleep(5)
    else:
        raise TimeoutError("Insufficient fresh measurements")

    save_csv(ue_rows, output / f"{stage}_ue.csv")
    save_csv(cell_rows, output / f"{stage}_cell.csv")

    if not all(verify_row(row, expected_dl) for row in ue_rows):
        raise RuntimeError(
            f"Unexpected configuration during {stage}"
        )

    usage = [calculate_prb_usage(row) for row in cell_rows]

    summary = {
        "stage": stage,
        "samples": len(ue_rows),
        "max_dl_mcs": expected_dl,
        "mean_dl_mbps": mean(
            float(row["dl_brate"]) / 1e6 for row in ue_rows
        ),
        "mean_ul_mbps": mean(
            float(row["ul_brate"]) / 1e6 for row in ue_rows
        ),
        "mean_dl_mcs": mean(
            float(row["dl_mcs"]) for row in ue_rows
        ),
        "mean_ul_mcs": mean(
            float(row["ul_mcs"]) for row in ue_rows
        ),
        "mean_dl_prbs": mean(item[0] for item in usage),
        "mean_ul_prbs": mean(item[1] for item in usage),
    }

    print(json.dumps(summary, indent=4), flush=True)

    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    if not args.apply:
        parser.error("Use --apply to run the live experiment")

    timestamp = now()

    output = (
        Path.home()
        / "experimental-logs"
        / timestamp.strftime("%Y-%m-%d")
        / timestamp.strftime("mcp_mcs_%H%M%S_%f")
    )

    output.mkdir(parents=True, exist_ok=False)

    print(f"Experiment directory: {output}", flush=True)

    results = {
        "started": timestamp.isoformat(),
        "stages": [],
        "commands": [],
        "fallback_used": False,
        "completed": False,
    }

    recovery_required = False

    try:
        print("Checking original configuration...", flush=True)

        wait_for_configuration(BASELINE_DL, now())

        results["stages"].append(
            collect_stage("baseline", BASELINE_DL, output)
        )

        recovery_required = True
        submitted = now()

        response = call_mcp(RESTRICTED_DL)
        results["commands"].append({
            "submitted": submitted.isoformat(),
            "limit": RESTRICTED_DL,
            "response": response,
        })

        wait_for_configuration(RESTRICTED_DL, submitted)

        results["stages"].append(
            collect_stage("restricted", RESTRICTED_DL, output)
        )

        submitted = now()

        response = call_mcp(BASELINE_DL)
        results["commands"].append({
            "submitted": submitted.isoformat(),
            "limit": BASELINE_DL,
            "response": response,
        })

        wait_for_configuration(BASELINE_DL, submitted)
        recovery_required = False

        results["stages"].append(
            collect_stage("restored", BASELINE_DL, output)
        )

        results["completed"] = True

    except BaseException as error:
        results["error"] = repr(error)
        raise

    finally:
        try:
            if recovery_required:
                print(
                    "\nAttempting independent configuration recovery...",
                    flush=True,
                )

                results["fallback_used"] = True
                recovery_time = now()

                results["fallback_response"] = set_ue_mcs_limits(
                    RNTI,
                    max_dl_mcs=BASELINE_DL,
                )

                wait_for_configuration(BASELINE_DL, recovery_time)
                results["fallback_verified"] = True

        finally:
            results["finished"] = now().isoformat()

            with (output / "results.json").open("w") as file:
                json.dump(results, file, indent=4)

            print(f"\nResults saved to {output}", flush=True)

    print("\nMCP MCS experiment completed successfully.")


if __name__ == "__main__":
    main()
