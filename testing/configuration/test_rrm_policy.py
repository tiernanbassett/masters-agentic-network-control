import json
import unittest
from collections import deque
from unittest.mock import Mock, patch
from ai_nn_controller.AicController import AicController

from aic_app import SrsranConfigApp
from ai_nn_controller.decorators.command_validator import (
    has_validator,
    validate_command,
)
from ai_nn_controller.registry import execute_command, has_command
import commands


class TestRRMPolicy(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not has_command("SET_RRM_POLICY"):
            commands.register_specific_commands()

    def setUp(self):
        self.params = {
            "node_id": 10,
            "plmn": "00101",
            "sst": 1,
            "sd": 0,
            "min_prb_policy_ratio": 10,
            "max_prb_policy_ratio": 70,
            "dedicated_ratio": 0,
        }

    def validate(self):
        return validate_command(
            "SrsranConfig",
            SrsranConfigApp,
            "SET_RRM_POLICY",
            self.params,
        )

    def test_control_function_registered(self):
        self.assertIn(
            "SET_RRM_POLICY",
            SrsranConfigApp.control_functions[10],
        )

    def test_validator_registered(self):
        self.assertTrue(
            has_validator("SrsranConfig", "SET_RRM_POLICY")
        )

    def test_command_registered(self):
        self.assertTrue(has_command("SET_RRM_POLICY"))

    def test_valid_configuration(self):
        valid, error = self.validate()
        self.assertTrue(valid)
        self.assertIsNone(error)

    def test_invalid_node(self):
        self.params["node_id"] = 11
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_invalid_plmn(self):
        self.params["plmn"] = "ABCDE"
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_invalid_sst(self):
        self.params["sst"] = 256
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_invalid_sd(self):
        self.params["sd"] = 16777216
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_negative_ratio(self):
        self.params["min_prb_policy_ratio"] = -1
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_ratio_above_100(self):
        self.params["max_prb_policy_ratio"] = 101
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_minimum_exceeds_maximum(self):
        self.params["min_prb_policy_ratio"] = 80
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_dedicated_exceeds_maximum(self):
        self.params["dedicated_ratio"] = 80
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_missing_parameter(self):
        del self.params["sst"]
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_unexpected_parameter(self):
        self.params["unexpected"] = 10
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_boolean_ratio(self):
        self.params["max_prb_policy_ratio"] = True
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_float_ratio(self):
        self.params["max_prb_policy_ratio"] = 50.5
        valid, _ = self.validate()
        self.assertFalse(valid)

    def test_command_serialisation(self):
        value = self.params.copy()
        node_id = value.pop("node_id")

        payload = execute_command(
            "SET_RRM_POLICY", node_id, value
        )

        expected = {
            "cmd": "rrm_policy_ratio_set",
            "policies": {
                "resourceType": "PRB",
                "rRMPolicyMemberList": [
                    {
                        "plmn": "00101",
                        "sst": 1,
                        "sd": 0,
                    }
                ],
                "min_prb_policy_ratio": 10,
                "max_prb_policy_ratio": 70,
                "dedicated_ratio": 0,
            },
        }

        self.assertEqual(json.loads(payload), expected)
    
    def test_omitted_sd(self):
        del self.params["sd"]
        self.assertEqual(self.validate(), (True, None))

    def test_omitted_sd_serialisation(self):
        value = self.params.copy()
        node_id = value.pop("node_id")
        del value["sd"]

        payload = json.loads(
            execute_command("SET_RRM_POLICY", node_id, value)
        )

        member = payload["policies"]["rRMPolicyMemberList"][0]

        self.assertEqual(member, {"plmn": "00101", "sst": 1})
        self.assertNotIn("sd", member)

    def test_zero_maximum_ratio(self):
        self.params["min_prb_policy_ratio"] = 0
        self.params["max_prb_policy_ratio"] = 0
        self.assertFalse(self.validate()[0])

    def test_reserved_sd(self):
        self.params["sd"] = 0xFFFFFF
        self.assertFalse(self.validate()[0])

    def test_maximum_valid_sd(self):
        self.params["sd"] = 0xFFFFFE
        self.assertEqual(self.validate(), (True, None))

    def test_nonzero_dedicated_ratio(self):
        self.params["dedicated_ratio"] = 5
        self.assertFalse(self.validate()[0])

    def test_boolean_dedicated_ratio(self):
        self.params["dedicated_ratio"] = False
        self.assertFalse(self.validate()[0])

    def test_baseline_configuration(self):
        del self.params["sd"]
        self.params["min_prb_policy_ratio"] = 0
        self.params["max_prb_policy_ratio"] = 100
        self.assertEqual(self.validate(), (True, None))

    def test_restricted_configuration(self):
        del self.params["sd"]
        self.params["min_prb_policy_ratio"] = 0
        self.params["max_prb_policy_ratio"] = 50
        self.assertEqual(self.validate(), (True, None))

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
            {"command": "SET_RRM_POLICY", "payload": payload},
        )

        self.assertEqual(result["status"], "sent")
        controller.send_command.assert_called_once()

    def test_invalid_manual_command_blocked(self):
        controller = self.create_mock_controller()

        payload = self.params.copy()
        node_id = payload.pop("node_id")
        payload["min_prb_policy_ratio"] = 90

        result = AicController.send_manual_control(
            controller,
            "SrsranConfig",
            node_id,
            {"command": "SET_RRM_POLICY", "payload": payload},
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
                "SET_RRM_POLICY",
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
        payload["min_prb_policy_ratio"] = 90

        with patch.object(SrsranConfigApp, "send_commands", deque()):
            SrsranConfigApp.add_command((
                "SET_RRM_POLICY",
                {"node_id": node_id, "value": payload},
            ))

            AicController.process_commands(
                controller, SrsranConfigApp
            )

            controller.policy_engine.enforce.assert_not_called()
            controller.send_command.assert_not_called()


if __name__ == "__main__":
    unittest.main()