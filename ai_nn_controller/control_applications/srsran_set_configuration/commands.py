
# Copyright (c) 2026 Trinity College Dublin
#
# This file is dual-licensed:
# - under the AGPL (see LICENSE)
# - under a commercial licence (contact infoknex@tcd.ie)

"""
Command Definitions for srsRAN Configuration.

This module defines commands for configuring OCUDU through AI-NNC.
Commands are registered with the ai_nn_controller framework.

To add a new command:
1. Define a handler function that takes (node_id, value) and returns JSON
2. Define the JSON schema for the command parameters
3. Register the command using register_specific_commands()
"""

import json
import math
from ai_nn_controller.registry import register_command


# =============================================================================
# Command Handlers
# =============================================================================

def set_ue_prb_limits_handler(node_id: int, value: dict) -> str:
    """Validate and serialise UE PRB limits for OCUDU."""

    if type(node_id) is not int or node_id != 10:
        raise ValueError("SET_UE_PRB_LIMITS only supports node 10")

    if not isinstance(value, dict):
        raise ValueError("Command value must be a dictionary")

    allowed_fields = {"rnti", "max_dl_prbs", "max_ul_prbs"}

    if set(value) - allowed_fields:
        raise ValueError("Unexpected PRB configuration parameters")

    rnti = value.get("rnti")

    if type(rnti) is not int or not 1 <= rnti <= 65519:
        raise ValueError("Invalid C-RNTI")

    if "max_dl_prbs" not in value and "max_ul_prbs" not in value:
        raise ValueError("At least one PRB limit must be provided")

    payload = {
        "cmd": "ue_prb_limits_set",
        "rnti": rnti,
    }

    for field in ("max_dl_prbs", "max_ul_prbs"):
        if field in value:
            limit = value[field]

            if type(limit) is not int or not 1 <= limit <= 275:
                raise ValueError(f"{field} must be an integer between 1 and 275")

            payload[field] = limit

    return json.dumps(payload)


def set_ue_mcs_limits_handler(node_id: int, value: dict) -> str:
    """Validate and serialise UE MCS limits for OCUDU."""

    if type(node_id) is not int or node_id != 10:
        raise ValueError("SET_UE_MCS_LIMITS only supports node 10")

    if not isinstance(value, dict):
        raise ValueError("Command value must be a dictionary")

    allowed_fields = {"rnti", "max_dl_mcs", "max_ul_mcs"}

    if set(value) - allowed_fields:
        raise ValueError("Unexpected MCS configuration parameters")

    rnti = value.get("rnti")

    if type(rnti) is not int or not 1 <= rnti <= 65519:
        raise ValueError("Invalid C-RNTI")

    if "max_dl_mcs" not in value and "max_ul_mcs" not in value:
        raise ValueError("At least one MCS limit must be provided")

    payload = {
        "cmd": "ue_mcs_limits_set",
        "rnti": rnti,
    }

    for field in ("max_dl_mcs", "max_ul_mcs"):
        if field in value:
            limit = value[field]

            if type(limit) is not int or not 0 <= limit <= 28:
                raise ValueError(f"{field} must be an integer between 0 and 28")

            payload[field] = limit

    return json.dumps(payload)


def set_ssb_power_handler(node_id: int, value: dict) -> str:
    """Validate and serialise cell SSB power for OCUDU."""

    if type(node_id) is not int or node_id != 10:
        raise ValueError("SET_SSB_POWER only supports node 10")

    if not isinstance(value, dict):
        raise ValueError("Command value must be a dictionary")

    required = {"plmn", "nci", "ssb_block_power_dbm"}

    if set(value) != required:
        raise ValueError("Invalid SSB configuration parameters")

    plmn = value["plmn"]
    nci = value["nci"]
    power = value["ssb_block_power_dbm"]

    if (
        not isinstance(plmn, str)
        or len(plmn) not in (5, 6)
        or not plmn.isascii()
        or not plmn.isdigit()
    ):
        raise ValueError("Invalid PLMN")

    if type(nci) is not int or not 0 <= nci < 2**36:
        raise ValueError("Invalid NCI")

    if type(power) is not int or not -60 <= power <= 50:
        raise ValueError(
            "SSB power must be an integer between -60 and 50 dBm"
        )

    payload = {
        "cmd": "ssb_set",
        "cells": [
            {
                "plmn": plmn,
                "nci": nci,
                "ssb_block_power_dbm": power,
            }
        ],
    }

    return json.dumps(payload)


def set_ue_pusch_power_control_handler(node_id: int, value: dict) -> str:
    """Validate and serialise a UE PUSCH target SINR request."""

    if type(node_id) is not int or node_id != 10:
        raise ValueError("SET_UE_PUSCH_POWER_CONTROL only supports node 10")

    if not isinstance(value, dict):
        raise ValueError("Command value must be a dictionary")

    if set(value) != {"rnti", "target_sinr_db"}:
        raise ValueError("Invalid UE power configuration parameters")

    rnti = value["rnti"]
    target = value["target_sinr_db"]

    if type(rnti) is not int or not 1 <= rnti <= 65519:
        raise ValueError("Invalid C-RNTI")

    if (
        type(target) not in (int, float)
        or not -5 <= target <= 30
        or not math.isfinite(target)
    ):
        raise ValueError("Target SINR must be between -5 and 30 dB")

    payload = {
        "cmd": "ue_pusch_power_control_set",
        "rnti": rnti,
        "target_sinr_db": target,
    }

    return json.dumps(payload, allow_nan=False)


def set_rrm_policy_handler(node_id: int, value: dict) -> str:
    """Validate and serialise an OCUDU slice RRM policy."""

    if type(node_id) is not int or node_id != 10:
        raise ValueError("SET_RRM_POLICY only supports node 10")

    if not isinstance(value, dict):
        raise ValueError("Command value must be a dictionary")

    required = {
        "plmn",
        "sst",
        "min_prb_policy_ratio",
        "max_prb_policy_ratio",
        "dedicated_ratio",
    }

    if not required.issubset(value):
        raise ValueError("Missing required RRM parameters")

    if set(value) - (required | {"sd"}):
        raise ValueError("Unexpected RRM parameters")

    plmn = value["plmn"]

    if (
        not isinstance(plmn, str)
        or len(plmn) not in (5, 6)
        or not plmn.isascii()
        or not plmn.isdigit()
    ):
        raise ValueError("Invalid PLMN")

    sst = value["sst"]

    if type(sst) is not int or not 0 <= sst <= 255:
        raise ValueError("Invalid SST")

    member = {
        "plmn": plmn,
        "sst": sst,
    }

    if "sd" in value:
        sd = value["sd"]

        if type(sd) is not int or not 0 <= sd <= 0xFFFFFE:
            raise ValueError("Invalid SD")

        member["sd"] = sd

    minimum = value["min_prb_policy_ratio"]
    maximum = value["max_prb_policy_ratio"]
    dedicated = value["dedicated_ratio"]

    if type(minimum) is not int or not 0 <= minimum <= 100:
        raise ValueError("Invalid minimum PRB ratio")

    if type(maximum) is not int or not 1 <= maximum <= 100:
        raise ValueError("Invalid maximum PRB ratio")

    if minimum > maximum:
        raise ValueError("Minimum PRB ratio cannot exceed maximum")

    if type(dedicated) is not int or dedicated != 0:
        raise ValueError("Dedicated PRB ratio must be zero")

    payload = {
        "cmd": "rrm_policy_ratio_set",
        "policies": {
            "resourceType": "PRB",
            "rRMPolicyMemberList": [member],
            "min_prb_policy_ratio": minimum,
            "max_prb_policy_ratio": maximum,
            "dedicated_ratio": dedicated,
        },
    }

    return json.dumps(payload)


# =============================================================================
# Command Schemas (for MCP tool generation)
# =============================================================================

SET_UE_PRB_LIMITS_SCHEMA = {
    "description": (
        "Configure maximum downlink and/or uplink PRB grant limits "
        "for an individual UE. Unspecified limits remain unchanged."
    ),
    "properties": {
        "node_id": {
            "type": "integer",
            "enum": [10],
            "description": "Target srsRAN node ID"
        },
        "rnti": {
            "type": "integer",
            "minimum": 1,
            "maximum": 65519,
            "description": "Target UE C-RNTI"
        },
        "max_dl_prbs": {
            "type": "integer",
            "minimum": 1,
            "maximum": 275,
            "description": "Maximum downlink PRBs per grant"
        },
        "max_ul_prbs": {
            "type": "integer",
            "minimum": 1,
            "maximum": 275,
            "description": "Maximum uplink PRBs per grant"
        }
    },
    "required": ["node_id", "rnti"],
    "anyOf": [
        {"required": ["max_dl_prbs"]},
        {"required": ["max_ul_prbs"]}
    ],
    "additionalProperties": False
}


SET_UE_MCS_LIMITS_SCHEMA = {
    "description": (
        "Configure maximum downlink and/or uplink MCS indices "
        "for an individual UE. Unspecified limits remain unchanged"
    ),
    "properties": {
        "node_id": {
            "type": "integer",
            "enum": [10],
            "description": "Target srsRAN node ID"
        },
        "rnti": {
            "type": "integer",
            "minimum": 1,
            "maximum": 65519,
            "description": "Target UE C-RNTI"
        },
        "max_dl_mcs": {
            "type": "integer",
            "minimum": 0,
            "maximum": 28,
            "description": "Maximum downlink MCS index"
        },
        "max_ul_mcs": {
            "type": "integer",
            "minimum": 0,
            "maximum": 28,
            "description": "Maximum uplink MCS index"
        }
    },
    "required": ["node_id", "rnti"],
    "anyOf": [
        {"required": ["max_dl_mcs"]},
        {"required": ["max_ul_mcs"]}
    ],
    "additionalProperties": False
}


SET_SSB_POWER_SCHEMA = {
    "description": (
        "Configure the synchronisation signal block power "
        "of an individual cell in dBm"
    ),
    "properties": {
        "node_id": {
            "type": "integer",
            "enum": [10],
            "description": "Target srsRAN node ID"
        },
        "plmn": {
            "type": "string",
            "pattern": "^[0-9]{5,6}$",
            "description": "Target network PLMN identifier"
        },
        "nci": {
            "type": "integer",
            "minimum": 0,
            "maximum": 68719476735,
            "description": "NR Cell Identity"
        },
        "ssb_block_power_dbm": {
            "type": "integer",
            "minimum": -60,
            "maximum": 50,
            "description": "SSB block power in dBm"
        }
    },
    "required": [
        "node_id",
        "plmn",
        "nci",
        "ssb_block_power_dbm"
    ],
    "additionalProperties": False
}


SET_UE_PUSCH_POWER_CONTROL_SCHEMA = {
    "description": (
        "Configure the target uplink PUSCH SINR for an individual "
        "UE in dB. Fractional target values are supported"
    ),
    "properties": {
        "node_id": {
            "type": "integer",
            "enum": [10],
            "description": "Target srsRAN node ID"
        },
        "rnti": {
            "type": "integer",
            "minimum": 1,
            "maximum": 65519,
            "description": "Target UE C-RNTI"
        },
        "target_sinr_db": {
            "type": "number",
            "minimum": -5,
            "maximum": 30,
            "description": "Target PUSCH SINR in dB"
        }
    },
    "required": [
        "node_id",
        "rnti",
        "target_sinr_db"
    ],
    "additionalProperties": False
}


SET_RRM_POLICY_SCHEMA = {
    "description": (
        "Configure minimum and maximum PRB allocation ratios "
        "for a network slice. Omit SD for slices without a "
        "slice differentiator"
    ),
    "properties": {
        "node_id": {
            "type": "integer",
            "enum": [10],
            "description": "Target srsRAN node ID"
        },
        "plmn": {
            "type": "string",
            "pattern": "^[0-9]{5,6}$",
            "description": "Target network PLMN identifier"
        },
        "sst": {
            "type": "integer",
            "minimum": 0,
            "maximum": 255,
            "description": "Slice/service type"
        },
        "sd": {
            "type": "integer",
            "minimum": 0,
            "maximum": 16777214,
            "description": "Optional slice differentiator"
        },
        "min_prb_policy_ratio": {
            "type": "integer",
            "minimum": 0,
            "maximum": 100,
            "description": "Minimum PRB allocation percentage"
        },
        "max_prb_policy_ratio": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100,
            "description": "Maximum PRB allocation percentage"
        },
        "dedicated_ratio": {
            "type": "integer",
            "enum": [0],
            "description": "Dedicated PRB ratio, currently fixed at zero"
        }
    },
    "required": [
        "node_id",
        "plmn",
        "sst",
        "min_prb_policy_ratio",
        "max_prb_policy_ratio",
        "dedicated_ratio"
    ],
    "additionalProperties": False
}


# =============================================================================
# Register Commands with Framework
# =============================================================================

def register_specific_commands():
    """Register srsRAN configuration commands with AI-NNC."""

    register_command(
        name="SET_UE_PRB_LIMITS",
        handler=set_ue_prb_limits_handler,
        schema=SET_UE_PRB_LIMITS_SCHEMA
    )

    register_command(
        name="SET_UE_MCS_LIMITS",
        handler=set_ue_mcs_limits_handler,
        schema=SET_UE_MCS_LIMITS_SCHEMA
    )

    register_command(
        name="SET_SSB_POWER",
        handler=set_ssb_power_handler,
        schema=SET_SSB_POWER_SCHEMA
    )

    register_command(
        name="SET_UE_PUSCH_POWER_CONTROL",
        handler=set_ue_pusch_power_control_handler,
        schema=SET_UE_PUSCH_POWER_CONTROL_SCHEMA
    )

    register_command(
        name="SET_RRM_POLICY",
        handler=set_rrm_policy_handler,
        schema=SET_RRM_POLICY_SCHEMA
    )


# Explicit capability metadata for plugin-style registration
COMMAND_CAPABILITIES = [
    "SET_UE_PUSCH_POWER_CONTROL",
    "SET_SSB_POWER",
    "SET_UE_PRB_LIMITS",
    "SET_UE_MCS_LIMITS",
    "SET_RRM_POLICY",
]


def get_command_capabilities() -> list[str]:
    """Return command capability names exposed by this application."""
    return list(COMMAND_CAPABILITIES)
