"""End-to-end AI-NNC MCP UE PUSCH power control experiment."""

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
from runtime_ue_power_control import (
    build_ue_power_payload,
    set_ue_power_control,
)


RNTI = 68
BASELINE = 10


def now():
    return datetime.now(timezone.utc)


def call_mcp(target):
    payload = {
        "name": "SrsranConfig_set_ue_pusch_power_control",
        "arguments": {
            "node_id": 10,
            "rnti": RNTI,
            "target_sinr_db": target,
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

    print(f"\nSubmitting target SINR: {target} dB", flush=True)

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


def wait_for_acknowledgement(target, submitted, timeout=20):
    deadline = time.monotonic() + timeout
    expected = build_ue_power_payload(RNTI, target)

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
            if "OCUDU acknowledged ue_pusch_power_control_set" not in line:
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

    raise TimeoutError("UE power acknowledgement not observed")


def collect_stage(stage, target, output):
    print(f"\nCollecting {stage} measurements...", flush=True)

    ue_rows, cell_rows = collect_fresh_measurements(5, 120)

    save_csv(ue_rows, output / f"{stage}_ue.csv")
    save_csv(cell_rows, output / f"{stage}_cell.csv")

    expected = {
        "rnti": RNTI,
        "pci": 1,
        "target_pusch_sinr_db": target,
        "max_dl_prbs": 275,
        "max_ul_prbs": 275,
        "max_dl_mcs": 28,
        "max_ul_mcs": 28,
    }

    for row in ue_rows:
        for field, value in expected.items():
            if float(row[field]) != value:
                raise RuntimeError(
                    f"Unexpected {field}: {row[field]}, expected {value}"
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
        "requested_target_db": target,
        "measured_target_db": average("target_pusch_sinr_db"),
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
        "prb_limits_preserved": True,
        "mcs_limits_preserved": True,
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
        / timestamp.strftime("mcp_ue_power_%H%M%S_%f")
    )

    output.mkdir(parents=True, exist_ok=False)

    print(f"Experiment directory: {output}", flush=True)

    results = {
        "started": timestamp.isoformat(),
        "commands": [],
        "stages": [],
        "fallback_used": False,
        "completed": False,
        "direct_target_telemetry": True,
        "physical_rf_verified": False,
    }

    recovery_required = False

    def execute(target):
        submitted = now()

        record = {
            "submitted": submitted.isoformat(),
            "target_sinr_db": target,
        }

        results["commands"].append(record)

        record["response"] = call_mcp(target)

        record["acknowledgement"] = wait_for_acknowledgement(
            target, submitted
        )

    try:
        results["stages"].append(
            collect_stage("baseline", BASELINE, output)
        )

        recovery_required = True

        for stage, target in [
            ("increased", 15),
            ("reduced", 5),
            ("fractional", 12.5),
            ("restored", BASELINE),
        ]:
            execute(target)

            results["stages"].append(
                collect_stage(stage, target, output)
            )

        recovery_required = False
        results["completed"] = True

    except BaseException as error:
        results["error"] = repr(error)
        raise

    finally:
        try:
            if recovery_required:
                print(
                    "\nAttempting independent UE power recovery...",
                    flush=True,
                )

                results["fallback_used"] = True

                results["fallback_response"] = set_ue_power_control(
                    RNTI, BASELINE
                )

                results["fallback_measurements"] = collect_stage(
                    "fallback", BASELINE, output
                )

                results["fallback_verified"] = True

        finally:
            results["finished"] = now().isoformat()

            with (output / "results.json").open("w") as file:
                json.dump(results, file, indent=4)

            print(f"\nResults saved to {output}", flush=True)

    print("\nMCP UE power experiment completed successfully.")


if __name__ == "__main__":
    main()
