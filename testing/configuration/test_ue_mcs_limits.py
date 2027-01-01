import json
import unittest
from collections import deque
from unittest.mock import Mock, patch

from ai_nn_controller.AicController import AicController
from ai_nn_controller.decorators.command_validator import (
    has_validator,
    validate_command,
)
from ai_nn_controller.registry import execute_command, has_command

from aic_app import SrsranConfigApp
import commands


class TestUEMCSLimits(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not has_command("SET_UE_MCS_LIMITS"):
            commands.register_specific_commands()

    def setUp(self):
        self.params = {
            "node_id": 10,
            "rnti": 68,
            "max_dl_mcs": 18,
            "max_ul_mcs": 15,
        }

    def validate(self):
        return validate_command(
            "SrsranConfig",
            SrsranConfigApp,
            "SET_UE_MCS_LIMITS",
            self.params,
        )

    def assert_rejected(self):
        valid, error = self.validate()
        self.assertFalse(valid)
        self.assertIsNotNone(error)

    def test_control_function_registered(self):
        self.assertIn(
            "SET_UE_MCS_LIMITS",
            SrsranConfigApp.control_functions[10],
        )

    def test_validator_registered(self):
        self.assertTrue(
            has_validator("SrsranConfig", "SET_UE_MCS_LIMITS")
        )

    def test_command_registered(self):
        self.assertTrue(has_command("SET_UE_MCS_LIMITS"))

    def test_capability_registered(self):
        self.assertIn(
            "SET_UE_MCS_LIMITS",
            commands.get_command_capabilities(),
        )

    def test_valid_configuration(self):
        self.assertEqual(self.validate(), (True, None))

    def test_downlink_only(self):
        del self.params["max_ul_mcs"]
        self.assertEqual(self.validate(), (True, None))

    def test_uplink_only(self):
        del self.params["max_dl_mcs"]
        self.assertEqual(self.validate(), (True, None))

    def test_valid_boundaries(self):
        for rnti in (1, 65519):
            for limit in (0, 1, 28):
                with self.subTest(rnti=rnti, limit=limit):
                    self.params["rnti"] = rnti
                    self.params["max_dl_mcs"] = limit
                    self.params["max_ul_mcs"] = limit
                    self.assertEqual(self.validate(), (True, None))

    def test_invalid_node(self):
        for value in (11, True, 10.0, "10", None):
            with self.subTest(value=value):
                self.params["node_id"] = value
                self.assert_rejected()

    def test_missing_node(self):
        del self.params["node_id"]
        self.assert_rejected()

    def test_invalid_rnti(self):
        for value in (0, -1, 65520, True, 68.0, "68", None):
            with self.subTest(value=value):
                self.params["rnti"] = value
                self.assert_rejected()

    def test_missing_rnti(self):
        del self.params["rnti"]
        self.assert_rejected()

    def test_missing_both_limits(self):
        del self.params["max_dl_mcs"]
        del self.params["max_ul_mcs"]
        self.assert_rejected()

    def test_invalid_downlink_limit(self):
        for value in (-1, 29, True, 18.0, "18", None):
            with self.subTest(value=value):
                self.params["max_dl_mcs"] = value
                self.assert_rejected()

    def test_invalid_uplink_limit(self):
        for value in (-1, 29, False, 15.0, "15", None):
            with self.subTest(value=value):
                self.params["max_ul_mcs"] = value
                self.assert_rejected()

    def test_unexpected_parameter(self):
        self.params["unexpected"] = 10
        self.assert_rejected()

    def test_command_override_rejected(self):
        self.params["cmd"] = "rrm_policy_ratio_set"
        self.assert_rejected()

    def test_command_serialisation(self):
        value = self.params.copy()
        node_id = value.pop("node_id")

        payload = execute_command(
            "SET_UE_MCS_LIMITS", node_id, value
        )

        self.assertEqual(
            json.loads(payload),
            {
                "cmd": "ue_mcs_limits_set",
                "rnti": 68,
                "max_dl_mcs": 18,
                "max_ul_mcs": 15,
            },
        )

    def test_downlink_only_serialisation(self):
        payload = execute_command(
            "SET_UE_MCS_LIMITS",
            10,
            {"rnti": 68, "max_dl_mcs": 18},
        )

        self.assertEqual(
            json.loads(payload),
            {
                "cmd": "ue_mcs_limits_set",
                "rnti": 68,
                "max_dl_mcs": 18,
            },
        )

    def test_uplink_only_serialisation(self):
        payload = execute_command(
            "SET_UE_MCS_LIMITS",
            10,
            {"rnti": 68, "max_ul_mcs": 15},
        )

        self.assertEqual(
            json.loads(payload),
            {
                "cmd": "ue_mcs_limits_set",
                "rnti": 68,
                "max_ul_mcs": 15,
            },
        )

    def test_restore_original_limits(self):
        payload = execute_command(
            "SET_UE_MCS_LIMITS",
            10,
            {
                "rnti": 68,
                "max_dl_mcs": 28,
                "max_ul_mcs": 28,
            },
        )

        self.assertEqual(
            json.loads(payload),
            {
                "cmd": "ue_mcs_limits_set",
                "rnti": 68,
                "max_dl_mcs": 28,
                "max_ul_mcs": 28,
            },
        )

    def test_handler_rejects_invalid_limit(self):
        with self.assertRaises(ValueError):
            commands.set_ue_mcs_limits_handler(
                10, {"rnti": 68, "max_dl_mcs": 29}
            )

    def test_handler_rejects_invalid_node(self):
        with self.assertRaises(ValueError):
            commands.set_ue_mcs_limits_handler(
                11, {"rnti": 68, "max_dl_mcs": 18}
            )

    def test_zero_downlink_mcs(self):
        self.params["max_dl_mcs"] = 0
        self.assertEqual(self.validate(), (True, None))

    def test_zero_uplink_mcs(self):
        self.params["max_ul_mcs"] = 0
        self.assertEqual(self.validate(), (True, None))

    def test_zero_mcs_serialisation(self):
        payload = execute_command(
            "SET_UE_MCS_LIMITS",
            10,
            {"rnti": 68, "max_dl_mcs": 0},
        )

        self.assertEqual(
            json.loads(payload),
            {
                "cmd": "ue_mcs_limits_set",
                "rnti": 68,
                "max_dl_mcs": 0,
            },
        )

    def test_prb_parameters_rejected(self):
        self.params["max_dl_prbs"] = 25
        self.assert_rejected()

    def test_prb_control_preserved(self):
        self.assertIn(
            "SET_UE_PRB_LIMITS",
            SrsranConfigApp.control_functions[10],
        )

    def create_mock_controller(self):
        controller = Mock(spec=AicController)

        controller.aic_app_instances = {
            "SrsranConfig": SrsranConfigApp
        }

        controller.policy_engine = Mock()
        controller.policy_engine.enforce.return_value = (True, None)

        controller.arbitrator = Mock()
        controller.arbitrator.allow.return_value = (True, None)

        controller.send_command = Mock()

        return controller

    def test_valid_manual_command_sent(self):
        controller = self.create_mock_controller()

        payload = self.params.copy()
        node_id = payload.pop("node_id")

        result = AicController.send_manual_control(
            controller,
            "SrsranConfig",
            node_id,
            {"command": "SET_UE_MCS_LIMITS", "payload": payload},
        )

        self.assertEqual(result["status"], "sent")
        controller.send_command.assert_called_once()

    def test_invalid_manual_command_blocked(self):
        controller = self.create_mock_controller()

        payload = self.params.copy()
        node_id = payload.pop("node_id")
        payload["max_dl_mcs"] = -1

        result = AicController.send_manual_control(
            controller,
            "SrsranConfig",
            node_id,
            {"command": "SET_UE_MCS_LIMITS", "payload": payload},
        )

        self.assertEqual(result["status"], "rejected")
        controller.policy_engine.enforce.assert_not_called()
        controller.send_command.assert_not_called()

    def test_valid_queued_command_sent(self):
        controller = self.create_mock_controller()

        payload = self.params.copy()
        node_id = payload.pop("node_id")

        with patch.object(SrsranConfigApp, "send_commands", deque()):
            SrsranConfigApp.add_command((
                "SET_UE_MCS_LIMITS",
                {"node_id": node_id, "value": payload},
            ))

            AicController.process_commands(
                controller, SrsranConfigApp
            )

            controller.send_command.assert_called_once()

    def test_invalid_queued_command_blocked(self):
        controller = self.create_mock_controller()

        payload = self.params.copy()
        node_id = payload.pop("node_id")
        payload["max_ul_mcs"] = 300

        with patch.object(SrsranConfigApp, "send_commands", deque()):
            SrsranConfigApp.add_command((
                "SET_UE_MCS_LIMITS",
                {"node_id": node_id, "value": payload},
            ))

            AicController.process_commands(
                controller, SrsranConfigApp
            )

            controller.policy_engine.enforce.assert_not_called()
            controller.send_command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
