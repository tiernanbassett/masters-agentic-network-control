import argparse
import json
from datetime import datetime, timezone

from runtime_ue_mcs_limits import (
    OCUDU_WS_URL,
    send_command,
    check_available_commands,
    get_version,
)


def set_rrm_policy(
    plmn="00101",
    sst=1,
    sd=None,
    min_ratio=0,
    max_ratio=100,
):
    """Update the configured PRB allocation ratios for a network slice."""

    if (
        not isinstance(plmn, str)
        or len(plmn) not in (5, 6)
        or not plmn.isascii()
        or not plmn.isdigit()
    ):
        raise ValueError("Invalid PLMN")

    if type(sst) is not int or not 0 <= sst <= 255:
        raise ValueError("Invalid SST")

    if sd is not None:
        if type(sd) is not int or not 0 <= sd <= 0xFFFFFE:
            raise ValueError("Invalid SD")

    if type(min_ratio) is not int or not 0 <= min_ratio <= 100:
        raise ValueError("Invalid minimum PRB ratio")

    if type(max_ratio) is not int or not 1 <= max_ratio <= 100:
        raise ValueError("Invalid maximum PRB ratio")

    if min_ratio > max_ratio:
        raise ValueError("Minimum ratio exceeds maximum ratio")

    member = {
        "plmn": plmn,
        "sst": sst,
    }

    if sd is not None:
        member["sd"] = sd

    payload = {
        "cmd": "rrm_policy_ratio_set",
        "policies": {
            "resourceType": "PRB",
            "rRMPolicyMemberList": [member],
            "min_prb_policy_ratio": min_ratio,
            "max_prb_policy_ratio": max_ratio,
            "dedicated_ratio": 0,
        },
    }

    return send_command(payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Test runtime RRM policy configuration in OCUDU"
    )

    parser.add_argument("--plmn", default="00101")
    parser.add_argument("--sst", type=int, default=1)
    parser.add_argument("--sd", type=int)
    parser.add_argument("--min", type=int, dest="min_ratio")
    parser.add_argument("--max", type=int, dest="max_ratio")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply configuration changes to the running gNB",
    )

    args = parser.parse_args()

    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"WebSocket URL: {OCUDU_WS_URL}")

    if args.min_ratio is None and args.max_ratio is None:
        if args.apply:
            parser.error("Provide minimum and maximum PRB ratios")

        print("\nOCUDU version:")
        print(json.dumps(get_version(), indent=4))

        print("\nAvailable commands:")
        print(json.dumps(check_available_commands(), indent=4))

    else:
        if not args.apply:
            parser.error("Use --apply to execute configuration changes")

        if args.min_ratio is None or args.max_ratio is None:
            parser.error("Provide both minimum and maximum PRB ratios")

        print(f"\nPLMN: {args.plmn}")
        print(f"SST: {args.sst}")
        print(f"SD: {args.sd}")
        print(f"Minimum PRB ratio: {args.min_ratio}%")
        print(f"Maximum PRB ratio: {args.max_ratio}%")

        response = set_rrm_policy(
            plmn=args.plmn,
            sst=args.sst,
            sd=args.sd,
            min_ratio=args.min_ratio,
            max_ratio=args.max_ratio,
        )

        print("\nOCUDU response:")
        print(json.dumps(response, indent=4))
