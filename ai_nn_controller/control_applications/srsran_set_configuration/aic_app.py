
# Copyright (c) 2026 Trinity College Dublin
#
# This file is dual-licensed:
# - under the AGPL (see LICENSE)
# - under a commercial licence (contact infoknex@tcd.ie)

"""
srsRAN Configuration Control Application.

Validates and submits UE PRB limits, UE MCS limits, slice RRM
policies, cell SSB power and UE PUSCH target SINR configuration
commands through AI-NNC.

Live execution is controlled independently by the wireless node.
"""

from ai_nn_controller.decorators.aic_app import aic_app
from ai_nn_controller.decorators.command_validator import command_validator
from ai_nn_controller.AicApp import AicApp
from ai_nn_controller.AicController import AicController
from typing import Optional, Tuple
import argparse

# Import commands module to register specific commands with the framework
import commands


@aic_app(name="SrsranConfig")
class SrsranConfigApp(AicApp):
    """
    Configuration control application for OCUDU.

    Validates UE, network slice and cell configuration requests
    before submitting commands through AI-NNC.
    """

    aic_app_id = 11
    control_loop_update_time = 2

    read_measurements = {}

    # Live execution is controlled separately by the wireless node.
    control_functions = {
        10: [
            "SET_RRM_POLICY",
            "SET_UE_PRB_LIMITS",
            "SET_UE_MCS_LIMITS",
            "SET_SSB_POWER",
            "SET_UE_PUSCH_POWER_CONTROL",
        ]
    }

    @classmethod
    @command_validator("SET_UE_PRB_LIMITS")
    def validate_set_ue_prb_limits(
        cls, params: dict
    ) -> Tuple[bool, Optional[str]]:
        """Validate a UE PRB configuration request."""

        if not isinstance(params, dict):
            return False, "Configuration parameters must be a dictionary"

        if "node_id" not in params:
            return False, "node_id parameter is required"

        value = params.copy()
        node_id = value.pop("node_id")

        try:
            commands.set_ue_prb_limits_handler(node_id, value)
        except ValueError as error:
            return False, str(error)

        return True, None

    @classmethod
    @command_validator("SET_UE_MCS_LIMITS")
    def validate_set_ue_mcs_limits(
        cls, params: dict
    ) -> Tuple[bool, Optional[str]]:
        """Validate a UE MCS configuration request."""

        if not isinstance(params, dict):
            return False, "Configuration parameters must be a dictionary"

        if "node_id" not in params:
            return False, "node_id parameter is required"

        value = params.copy()
        node_id = value.pop("node_id")

        try:
            commands.set_ue_mcs_limits_handler(node_id, value)
        except ValueError as error:
            return False, str(error)

        return True, None

    @classmethod
    @command_validator("SET_SSB_POWER")
    def validate_set_ssb_power(
        cls, params: dict
    ) -> Tuple[bool, Optional[str]]:
        """Validate a cell SSB power configuration request."""

        if not isinstance(params, dict):
            return False, "Configuration parameters must be a dictionary"

        if "node_id" not in params:
            return False, "node_id parameter is required"

        value = params.copy()
        node_id = value.pop("node_id")

        try:
            commands.set_ssb_power_handler(node_id, value)
        except ValueError as error:
            return False, str(error)

        return True, None

    @classmethod
    @command_validator("SET_UE_PUSCH_POWER_CONTROL")
    def validate_set_ue_pusch_power_control(
        cls, params: dict
    ) -> Tuple[bool, Optional[str]]:
        """Validate a UE PUSCH target SINR configuration request."""

        if not isinstance(params, dict):
            return False, "Configuration parameters must be a dictionary"

        if "node_id" not in params:
            return False, "node_id parameter is required"

        value = params.copy()
        node_id = value.pop("node_id")

        try:
            commands.set_ue_pusch_power_control_handler(node_id, value)
        except ValueError as error:
            return False, str(error)

        return True, None

    @classmethod
    @command_validator("SET_RRM_POLICY")
    def validate_set_rrm_policy(
        cls, params: dict
    ) -> Tuple[bool, Optional[str]]:
        """Validate a slice RRM configuration request."""

        if not isinstance(params, dict):
            return False, "Configuration parameters must be a dictionary"

        if "node_id" not in params:
            return False, "node_id parameter is required"

        value = params.copy()
        node_id = value.pop("node_id")

        try:
            commands.set_rrm_policy_handler(node_id, value)
        except ValueError as error:
            return False, str(error)

        return True, None

    @classmethod
    def process(cls, measurements):
        """Periodic processing for the configuration application."""
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="srsRAN Configuration Control Application"
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--port", "-p", type=int, default=8000)
    parser.add_argument("--host", type=str, default="0.0.0.0")
    args = parser.parse_args()

    AicController(
        with_api=True,
        api_host=args.host,
        api_port=args.port,
        verbose=args.verbose
    ).run()
