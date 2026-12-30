import argparse
import json
import math
from datetime import datetime, timezone

from runtime_ue_mcs_limits import (
    OCUDU_WS_URL,
    send_command,
    check_available_commands,
    get_version,
)


def build_ue_power_payload(rnti, target_sinr_db):
    """Validate and construct a UE PUSCH power control request."""

    if type(rnti) is not int or not 1 <= rnti <= 65519:
        raise ValueError("Invalid C-RNTI")

    if (
        type(target_sinr_db) not in (int, float)
        or not -5 <= target_sinr_db <= 30
        or not math.isfinite(target_sinr_db)
    ):
        raise ValueError("Target SINR must be between -5 and 30 dB")

    return {
        "cmd": "ue_pusch_power_control_set",
        "rnti": rnti,
        "target_sinr_db": target_sinr_db,
    }


def set_ue_power_control(rnti, target_sinr_db):
    """Update the configured PUSCH target SINR for a UE."""

    payload = build_ue_power_payload(rnti, target_sinr_db)

    return send_command(payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Test runtime UE PUSCH power control in OCUDU"
    )

    parser.add_argument("--rnti", type=int, default=68)
    parser.add_argument("--target-sinr", type=float, help="Target SINR in dB")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply configuration changes to the running gNB",
    )

    args = parser.parse_args()

    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"WebSocket URL: {OCUDU_WS_URL}")

    if args.target_sinr is None:
        if args.apply:
            parser.error("Provide a target SINR")

        print("\nOCUDU version:")
        print(json.dumps(get_version(), indent=4))

        print("\nAvailable commands:")
        print(json.dumps(check_available_commands(), indent=4))

    else:
        try:
            payload = build_ue_power_payload(args.rnti, args.target_sinr)
        except ValueError as exc:
            parser.error(str(exc))

        print(f"\nRNTI: {args.rnti}")
        print(f"Target PUSCH SINR: {args.target_sinr} dB")

        if not args.apply:
            print("\nDry run — no configuration changes applied:")
            print(json.dumps(payload, indent=4))

        else:
            response = set_ue_power_control(
                rnti=args.rnti,
                target_sinr_db=args.target_sinr,
            )

            print("\nOCUDU response:")
            print(json.dumps(response, indent=4))
