import json
import unittest

from ai_nn_controller.decorators.command_validator import (
    has_validator,
    validate_command,
)
from ai_nn_controller.registry import execute_command, has_command

from aic_app import SrsranConfigApp
import commands


class TestSSBPower(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not has_command("SET_SSB_POWER"):
            commands.register_specific_commands()

    def setUp(self):
        self.params = {
            "node_id": 10,
            "plmn": "00101",
            "nci": 6733824,
            "ssb_block_power_dbm": -20,
        }

    def validate(self):
        return validate_command(
            "SrsranConfig",
            SrsranConfigApp,
            "SET_SSB_POWER",
            self.params,
        )

    def test_control_registered(self):
        self.assertIn(
            "SET_SSB_POWER",
            SrsranConfigApp.control_functions[10],
        )

    def test_command_registered(self):
        self.assertTrue(has_command("SET_SSB_POWER"))

    def test_validator_registered(self):
        self.assertTrue(
            has_validator("SrsranConfig", "SET_SSB_POWER")
        )

    def test_capability_registered(self):
        self.assertIn(
            "SET_SSB_POWER",
            commands.get_command_capabilities(),
        )

    def test_valid_configuration(self):
        self.assertEqual(self.validate(), (True, None))

    def test_valid_power_values(self):
        for power in (-60, -20, -16, -12, 0, 50):
            with self.subTest(power=power):
                self.params["ssb_block_power_dbm"] = power
                self.assertEqual(self.validate(), (True, None))

    def test_invalid_power_values(self):
        for power in (-61, 51, True, False, -16.0, "-16", None):
            with self.subTest(power=power):
                self.params["ssb_block_power_dbm"] = power
                self.assertFalse(self.validate()[0])

    def test_invalid_node(self):
        for node in (11, True, 10.0, "10", None):
            with self.subTest(node=node):
                self.params["node_id"] = node
                self.assertFalse(self.validate()[0])

    def test_valid_nci_boundaries(self):
        for nci in (0, 2**36 - 1):
            with self.subTest(nci=nci):
                self.params["nci"] = nci
                self.assertEqual(self.validate(), (True, None))

    def test_invalid_nci(self):
        for nci in (-1, 2**36, True, 1.0, "6733824", None):
            with self.subTest(nci=nci):
                self.params["nci"] = nci
                self.assertFalse(self.validate()[0])

    def test_invalid_plmn(self):
        for plmn in ("001", "1234567", "ABCDE", 101, None):
            with self.subTest(plmn=plmn):
                self.params["plmn"] = plmn
                self.assertFalse(self.validate()[0])

    def test_non_ascii_plmn(self):
        self.params["plmn"] = "００１０１"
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

    def test_command_override(self):
        self.params["cmd"] = "ue_prb_limits_set"
        self.assertFalse(self.validate()[0])

    def test_serialisation(self):
        value = self.params.copy()
        node_id = value.pop("node_id")

        payload = execute_command(
            "SET_SSB_POWER", node_id, value
        )

        self.assertEqual(
            json.loads(payload),
            {
                "cmd": "ssb_set",
                "cells": [
                    {
                        "plmn": "00101",
                        "nci": 6733824,
                        "ssb_block_power_dbm": -20,
                    }
                ],
            },
        )

    def test_restoration(self):
        self.params["ssb_block_power_dbm"] = -16
        self.assertEqual(self.validate(), (True, None))


if __name__ == "__main__":
    unittest.main()
