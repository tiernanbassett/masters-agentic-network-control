"""End-to-end AI-NNC MCP slice RRM configuration experiment."""

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from collect_rrm_measurements import (
    collect_fresh_measurements,
    summarise,
    save_csv,
)
from runtime_rrm_policy import set_rrm_policy


BASELINE = 100
RESTRICTED = 50


def now():
    return datetime.now(timezone.utc)


def call_mcp(ratio):
    payload = {
        "name": "SrsranConfig_set_rrm_policy",
        "arguments": {
            "node_id": 10,
            "plmn": "00101",
            "sst": 1,
            "min_prb_policy_ratio": 0,
            "max_prb_policy_ratio": ratio,
            "dedicated_ratio": 0,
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

    print(f"\nSubmitting RRM maximum ratio: {ratio}%", flush=True)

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


def wait_for_acknowledgement(ratio, submitted, timeout=20):
    deadline = time.monotonic() + timeout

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
            if "OCUDU acknowledged rrm_policy_ratio_set" not in line:
                continue

            if "payload=" not in line:
                continue

            raw = line.split("payload=", 1)[1].split(" timestamp=", 1)[0]
            payload = json.loads(raw)

            expected = {
                "resourceType": "PRB",
                "rRMPolicyMemberList": [
                    {"plmn": "00101", "sst": 1}
                ],
                "min_prb_policy_ratio": 0,
                "max_prb_policy_ratio": ratio,
                "dedicated_ratio": 0,
            }

            if payload.get("policies") == expected:
                print(line, flush=True)
                return line

        time.sleep(2)

    raise TimeoutError("OCUDU acknowledgement not observed")


def collect_stage(stage, ratio, output):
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

    summary = summarise(ue_rows, cell_rows, stage, ratio)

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
        / timestamp.strftime("mcp_rrm_%H%M%S_%f")
    )

    output.mkdir(parents=True, exist_ok=False)

    print(f"Experiment directory: {output}", flush=True)

    results = {
        "started": timestamp.isoformat(),
        "stages": [],
        "commands": [],
        "fallback_used": False,
        "completed": False,
        "direct_ratio_telemetry": False,
    }

    recovery_required = False

    def execute(ratio):
        submitted = now()

        record = {
            "submitted": submitted.isoformat(),
            "requested_max_ratio": ratio,
        }

        results["commands"].append(record)

        record["response"] = call_mcp(ratio)

        record["acknowledgement"] = wait_for_acknowledgement(
            ratio, submitted
        )

    try:
        # Establish the known testbed baseline explicitly.
        execute(BASELINE)

        results["stages"].append(
            collect_stage("baseline", BASELINE, output)
        )

        recovery_required = True

        execute(RESTRICTED)

        results["stages"].append(
            collect_stage("restricted", RESTRICTED, output)
        )

        execute(BASELINE)

        results["stages"].append(
            collect_stage("restored", BASELINE, output)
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
                    "\nAttempting independent RRM recovery...",
                    flush=True,
                )

                results["fallback_used"] = True

                results["fallback_response"] = set_rrm_policy(
                    plmn="00101",
                    sst=1,
                    min_ratio=0,
                    max_ratio=100,
                )

                print("Independent recovery acknowledged.")

        finally:
            results["finished"] = now().isoformat()

            with (output / "results.json").open("w") as file:
                json.dump(results, file, indent=4)

            print(f"\nResults saved to {output}", flush=True)

    print("\nMCP RRM experiment completed.")
    print("Review scheduling effects and restoration measurements.")


if __name__ == "__main__":
    main()
