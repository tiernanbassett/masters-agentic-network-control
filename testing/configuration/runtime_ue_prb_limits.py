import json
import os
from datetime import datetime, timezone
import argparse

import websocket


OCUDU_WS_URL = os.getenv("OCUDU_WS_URL", "ws://10.53.1.3:8001")


def send_command(payload):
    """Send a command to OCUDU and validate its response."""

    ws = websocket.create_connection(OCUDU_WS_URL, timeout=5)

    try:
        ws.send(json.dumps(payload))
        response = json.loads(ws.recv())
    finally:
        ws.close()

    if not isinstance(response, dict):
        raise ValueError("Invalid OCUDU response")

    if response.get("cmd") != payload["cmd"]:
        raise ValueError(f"Unexpected OCUDU response: {response}")

    if "error" in response:
        raise RuntimeError(f"OCUDU rejected command: {response['error']}")

    if not isinstance(response.get("timestamp"), str):
        raise ValueError(f"Missing or invalid timestamp: {response}")

    if payload["cmd"] in ("help", "version") and "result" not in response:
        raise ValueError(f"Missing command result: {response}")

    return response


def check_available_commands():
    """Retrieve the commands supported by the running gNB."""

    return send_command({"cmd": "help"})


def get_version():
    """Retrieve the running OCUDU version."""

    return send_command({"cmd": "version"})

def set_ue_prb_limits(rnti, max_dl_prbs=None, max_ul_prbs=None):
    """Update the configured PRB grant limits for a UE."""

    if type(rnti) is not int or not 1 <= rnti <= 65519:
        raise ValueError("Invalid C-RNTI")

    if max_dl_prbs is None and max_ul_prbs is None:
        raise ValueError("At least one PRB limit must be provided")

    payload = {
        "cmd": "ue_prb_limits_set",
        "rnti": rnti,
    }

    if max_dl_prbs is not None:
        if type(max_dl_prbs) is not int or not 1 <= max_dl_prbs <= 275:
            raise ValueError("Invalid downlink PRB limit")

        payload["max_dl_prbs"] = max_dl_prbs

    if max_ul_prbs is not None:
        if type(max_ul_prbs) is not int or not 1 <= max_ul_prbs <= 275:
            raise ValueError("Invalid uplink PRB limit")

        payload["max_ul_prbs"] = max_ul_prbs

    return send_command(payload)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Test runtime UE PRB configuration in OCUDU"
    )

    parser.add_argument("--rnti", type=int, default=68)
    parser.add_argument("--dl", type=int, help="Maximum downlink PRBs")
    parser.add_argument("--ul", type=int, help="Maximum uplink PRBs")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply configuration changes to the running gNB",
    )

    args = parser.parse_args()

    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"WebSocket URL: {OCUDU_WS_URL}")

    if args.dl is None and args.ul is None:
        if args.apply:
            parser.error("Provide at least one PRB limit")

        print("\nOCUDU version:")
        print(json.dumps(get_version(), indent=4))

        print("\nAvailable commands:")
        print(json.dumps(check_available_commands(), indent=4))

    else:
        if not args.apply:
            parser.error("Use --apply to execute configuration changes")

        print(f"\nRNTI: {args.rnti}")
        print(f"Maximum DL PRBs: {args.dl}")
        print(f"Maximum UL PRBs: {args.ul}")

        response = set_ue_prb_limits(
            rnti=args.rnti,
            max_dl_prbs=args.dl,
            max_ul_prbs=args.ul,
        )

        print("\nOCUDU response:")
        print(json.dumps(response, indent=4))