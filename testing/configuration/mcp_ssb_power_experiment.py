"""End-to-end AI-NNC MCP SSB power experiment."""

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from collect_rrm_measurements import (
    collect_fresh_measurements,
    save_csv,
)
from runtime_ssb_power import (
    build_ssb_payload,
    set_ssb_power,
    get_version,
)


BASELINE = -16
PLMN = "00101"
NCI = 6733824


def now():
    return datetime.now(timezone.utc)


def call_mcp(power):
    payload = {
        "name": "SrsranConfig_set_ssb_power",
        "arguments": {
            "node_id": 10,
            "plmn": PLMN,
            "nci": NCI,
            "ssb_block_power_dbm": power,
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

    print(f"\nSubmitting SSB power: {power} dBm", flush=True)

    result = subprocess.run(
        [
            "docker", "exec", "-i", "srsran_config",
            "python3", "-c", client,
        ],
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


def wait_for_acknowledgement(power, submitted, timeout=20):
    deadline = time.monotonic() + timeout
    expected = build_ssb_payload(power, PLMN, NCI)

    while time.monotonic() < deadline:
        result = subprocess.run(
            [
                "docker", "logs",
                "--since", submitted.isoformat(),
                "srsran_node",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )

        for line in (result.stdout + result.stderr).splitlines():
            if "OCUDU acknowledged ssb_set" not in line:
                continue

            if "payload=" not in line:
                continue

            raw = line.split("payload=", 1)[1].split(
                " timestamp=", 1
            )[0]

            if json.loads(raw) == expected:
                print(line, flush=True)
                return line

        time.sleep(1)

    raise TimeoutError("SSB acknowledgement not observed")


def collect_stage(stage, power, output):
    print(f"\nCollecting {stage} measurements...", flush=True)

    ue_rows, cell_rows = collect_fresh_measurements(5, 120)

    save_csv(ue_rows, output / f"{stage}_ue.csv")
    save_csv(cell_rows, output / f"{stage}_cell.csv")

    expected = {
        "rnti": 68,
        "pci": 1,
        "max_dl_prbs": 275,
        "max_ul_prbs": 275,
        "max_dl_mcs": 28,
        "max_ul_mcs": 28,
        "target_pusch_sinr_db": 10,
    }

    for row in ue_rows:
        for field, value in expected.items():
            if float(row[field]) != value:
                raise RuntimeError(
                    f"Unexpected {field}: {row[field]}"
                )

        if not (
            float(row["dl_brate"]) > 0
            and float(row["ul_brate"]) > 0
        ):
            raise RuntimeError("Traffic continuity check failed")

    def average(field):
        return mean(float(row[field]) for row in ue_rows)

    summary = {
        "stage": stage,
        "requested_ssb_power_dbm": power,
        "samples": len(ue_rows),
        "first_timestamp": ue_rows[0]["time"],
        "last_timestamp": ue_rows[-1]["time"],
        "mean_dl_mbps": round(average("dl_brate") / 1e6, 2),
        "mean_ul_mbps": round(average("ul_brate") / 1e6, 2),
        "mean_dl_mcs": average("dl_mcs"),
        "mean_ul_mcs": average("ul_mcs"),
        "mean_cqi": average("cqi"),
        "mean_error_indications": mean(
            float(row["error_indication_count"])
            for row in cell_rows
        ),
        "ue_configuration_preserved": True,
        "traffic_observed": True,
    }

    save_csv([summary], output / f"{stage}_summary.csv")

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
        / timestamp.strftime("mcp_ssb_%H%M%S_%f")
    )

    output.mkdir(parents=True, exist_ok=False)

    print(f"Experiment directory: {output}", flush=True)

    results = {
        "started": timestamp.isoformat(),
        "commands": [],
        "stages": [],
        "fallback_used": False,
        "completed": False,
        "direct_ssb_telemetry": False,
        "physical_rf_verified": False,
    }

    recovery_required = False

    def execute(power):
        submitted = now()

        record = {
            "submitted": submitted.isoformat(),
            "requested_power_dbm": power,
        }

        results["commands"].append(record)

        record["response"] = call_mcp(power)

        record["acknowledgement"] = wait_for_acknowledgement(
            power, submitted
        )

        record["version_response"] = get_version()

        print("WebSocket responsiveness verified", flush=True)

    try:
        results["initial_version"] = get_version()

        execute(BASELINE)

        results["stages"].append(
            collect_stage("baseline", BASELINE, output)
        )

        recovery_required = True

        execute(-20)

        results["stages"].append(
            collect_stage("reduced", -20, output)
        )

        execute(-12)

        results["stages"].append(
            collect_stage("increased", -12, output)
        )

        execute(BASELINE)

        recovery_required = False

        results["stages"].append(
            collect_stage("restored", BASELINE, output)
        )

        results["completed"] = True

    except BaseException as error:
        results["error"] = repr(error)
        raise

    finally:
        try:
            if recovery_required:
                print(
                    "\nAttempting independent SSB recovery...",
                    flush=True,
                )

                results["fallback_used"] = True

                results["fallback_response"] = set_ssb_power(
                    BASELINE, PLMN, NCI
                )

                results["fallback_version"] = get_version()

                print("Independent recovery acknowledged.")

        finally:
            results["finished"] = now().isoformat()

            with (output / "results.json").open("w") as file:
                json.dump(results, file, indent=4)

            print(f"\nResults saved to {output}", flush=True)

    print("\nMCP SSB experiment completed successfully.")


if __name__ == "__main__":
    main()
