import json
import unittest

from ai_nn_controller.decorators.command_validator import (
    has_validator,
    validate_command,
)
from ai_nn_controller.registry import execute_command, has_command

from aic_app import SrsranConfigApp
import commands


COMMAND = "SET_UE_PUSCH_POWER_CONTROL"


class TestUEPowerControl(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not has_command(COMMAND):
            commands.register_specific_commands()

    def setUp(self):
        self.params = {
            "node_id": 10,
            "rnti": 68,
            "target_sinr_db": 15,
        }

    def validate(self):
        return validate_command(
            "SrsranConfig",
            SrsranConfigApp,
            COMMAND,
            self.params,
        )

    def test_control_registered(self):
        self.assertIn(COMMAND, SrsranConfigApp.control_functions[10])

    def test_command_registered(self):
        self.assertTrue(has_command(COMMAND))

    def test_validator_registered(self):
        self.assertTrue(has_validator("SrsranConfig", COMMAND))

    def test_capability_registered(self):
        self.assertIn(COMMAND, commands.get_command_capabilities())

    def test_valid_configuration(self):
        self.assertEqual(self.validate(), (True, None))

    def test_valid_targets(self):
        for target in (-5, -2.5, 0, 5, 10, 12.5, 15, 30):
            with self.subTest(target=target):
                self.params["target_sinr_db"] = target
                self.assertEqual(self.validate(), (True, None))

    def test_invalid_targets(self):
        for target in (-5.1, 30.1, -6, 31, "10", None, True, False):
            with self.subTest(target=target):
                self.params["target_sinr_db"] = target
                self.assertFalse(self.validate()[0])

    def test_nonfinite_targets(self):
        for target in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(target=target):
                self.params["target_sinr_db"] = target
                self.assertFalse(self.validate()[0])

    def test_invalid_rnti(self):
        for value in (0, -1, 65520, True, 68.0, "68", None):
            with self.subTest(value=value):
                self.params["rnti"] = value
                self.assertFalse(self.validate()[0])

    def test_valid_rnti_boundaries(self):
        for value in (1, 65519):
            with self.subTest(value=value):
                self.params["rnti"] = value
                self.assertEqual(self.validate(), (True, None))

    def test_invalid_node(self):
        for value in (11, True, 10.0, "10", None):
            with self.subTest(value=value):
                self.params["node_id"] = value
                self.assertFalse(self.validate()[0])

    def test_missing_fields(self):
        original = self.params.copy()

        for field in original:
            with self.subTest(field=field):
                self.params = original.copy()
                del self.params[field]
                self.assertFalse(self.validate()[0])

    def test_unexpected_parameter(self):
        self.params["unexpected"] = 1
        self.assertFalse(self.validate()[0])

    def test_measurement_field_rejected(self):
        self.params["target_pusch_sinr_db"] = 10
        self.assertFalse(self.validate()[0])

    def test_command_override(self):
        self.params["cmd"] = "ssb_set"
        self.assertFalse(self.validate()[0])

    def test_serialisation(self):
        payload = execute_command(
            COMMAND, 10, {"rnti": 68, "target_sinr_db": 15}
        )

        self.assertEqual(
            json.loads(payload),
            {
                "cmd": "ue_pusch_power_control_set",
                "rnti": 68,
                "target_sinr_db": 15,
            },
        )

    def test_fractional_serialisation(self):
        payload = execute_command(
            COMMAND, 10, {"rnti": 68, "target_sinr_db": 12.5}
        )

        self.assertEqual(
            json.loads(payload)["target_sinr_db"], 12.5
        )

    def test_restoration(self):
        self.params["target_sinr_db"] = 10
        self.assertEqual(self.validate(), (True, None))


if __name__ == "__main__":
    unittest.main()
