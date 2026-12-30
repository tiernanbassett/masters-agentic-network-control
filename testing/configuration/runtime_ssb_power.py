import argparse
import json
from datetime import datetime, timezone

from runtime_ue_mcs_limits import (
    OCUDU_WS_URL,
    send_command,
    check_available_commands,
    get_version,
)


def build_ssb_payload(
    ssb_block_power_dbm,
    plmn="00101",
    nci=6733824,
):
    """Validate and construct an SSB power configuration request."""

    if (
        not isinstance(plmn, str)
        or len(plmn) not in (5, 6)
        or not plmn.isascii()
        or not plmn.isdigit()
    ):
        raise ValueError("Invalid PLMN")

    if type(nci) is not int or not 0 <= nci < 2**36:
        raise ValueError("Invalid NCI")

    if (
        type(ssb_block_power_dbm) is not int
        or not -60 <= ssb_block_power_dbm <= 50
    ):
        raise ValueError("SSB power must be an integer between -60 and 50 dBm")

    return {
        "cmd": "ssb_set",
        "cells": [
            {
                "plmn": plmn,
                "nci": nci,
                "ssb_block_power_dbm": ssb_block_power_dbm,
            }
        ],
    }


def set_ssb_power(
    ssb_block_power_dbm,
    plmn="00101",
    nci=6733824,
):
    """Update the configured SSB block power for a cell."""

    payload = build_ssb_payload(
        ssb_block_power_dbm=ssb_block_power_dbm,
        plmn=plmn,
        nci=nci,
    )

    return send_command(payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Test runtime SSB power configuration in OCUDU"
    )

    parser.add_argument("--plmn", default="00101")
    parser.add_argument("--nci", type=int, default=6733824)
    parser.add_argument("--power", type=int, help="SSB block power in dBm")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply configuration changes to the running gNB",
    )

    args = parser.parse_args()

    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"WebSocket URL: {OCUDU_WS_URL}")

    if args.power is None:
        if args.apply:
            parser.error("Provide an SSB power value")

        print("\nOCUDU version:")
        print(json.dumps(get_version(), indent=4))

        print("\nAvailable commands:")
        print(json.dumps(check_available_commands(), indent=4))

    else:
        try:
            payload = build_ssb_payload(args.power, args.plmn, args.nci)
        except ValueError as exc:
            parser.error(str(exc))

        print(f"\nPLMN: {args.plmn}")
        print(f"NCI: {args.nci}")
        print(f"SSB block power: {args.power} dBm")

        if not args.apply:
            print("\nDry run — no configuration changes applied:")
            print(json.dumps(payload, indent=4))

        else:
            response = set_ssb_power(args.power, args.plmn, args.nci)

            print("\nOCUDU response:")
            print(json.dumps(response, indent=4))
