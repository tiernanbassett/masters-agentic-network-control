import json
import os
import unittest
from unittest.mock import Mock, patch

import websocket
from node import SrsranNode


class TestNodeSSBPower(unittest.TestCase):

    def setUp(self):
        self.node = SrsranNode.__new__(SrsranNode)
        self.node.config = {
            "ocudu_ws_url": "ws://ocudu_gnb:8001"
        }

        self.cell = {
            "plmn": "00101",
            "nci": 6733824,
            "ssb_block_power_dbm": -20,
        }

        self.payload = {
            "cmd": "ssb_set",
            "cells": [self.cell],
        }

        self.response = {
            "cmd": "ssb_set",
            "timestamp": "2027-01-01T15:00:00.000",
        }

        env_patch = patch.dict(os.environ, {}, clear=True)
        env_patch.start()
        self.addCleanup(env_patch.stop)

        ws_patch = patch("node.websocket.create_connection")
        self.connect = ws_patch.start()
        self.addCleanup(ws_patch.stop)

        self.ws = Mock()
        self.connect.return_value = self.ws
        self.ws.recv.return_value = json.dumps(self.response)

    def enable_execution(self):
        os.environ["OCUDU_SSB_EXECUTION_ENABLED"] = "true"

    def assert_blocked(self):
        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_control_registered(self):
        self.assertIn(
            "SET_SSB_POWER",
            self.node.available_controls,
        )

    def test_valid_payload(self):
        command = self.node._prepare_ocudu_ssb_command(self.payload)
        self.assertEqual(json.loads(command), self.payload)

    def test_disabled_by_default(self):
        self.assert_blocked()

    def test_explicitly_disabled(self):
        os.environ["OCUDU_SSB_EXECUTION_ENABLED"] = "false"
        self.assert_blocked()

    def test_other_flags_cannot_enable_ssb(self):
        os.environ["OCUDU_PRB_EXECUTION_ENABLED"] = "true"
        os.environ["OCUDU_MCS_EXECUTION_ENABLED"] = "true"
        os.environ["OCUDU_RRM_EXECUTION_ENABLED"] = "true"
        self.assert_blocked()

    def test_successful_execution(self):
        self.enable_execution()

        self.assertTrue(self.node.handle_command(self.payload))

        self.connect.assert_called_once_with(
            "ws://ocudu_gnb:8001",
            timeout=5,
        )

        self.ws.send.assert_called_once()

        sent = json.loads(self.ws.send.call_args.args[0])

        self.assertEqual(sent, self.payload)
        self.ws.recv.assert_called_once()
        self.ws.close.assert_called_once()

    def test_restoration(self):
        self.enable_execution()
        self.cell["ssb_block_power_dbm"] = -16

        self.assertTrue(self.node.handle_command(self.payload))

        sent = json.loads(self.ws.send.call_args.args[0])
        self.assertEqual(sent, self.payload)

    def test_unapproved_plmn(self):
        self.enable_execution()
        self.cell["plmn"] = "00102"
        self.assert_blocked()

    def test_unapproved_nci(self):
        self.enable_execution()
        self.cell["nci"] = 6733825
        self.assert_blocked()

    def test_invalid_nci_types(self):
        self.enable_execution()

        for value in (True, 6733824.0, "6733824", None):
            with self.subTest(value=value):
                self.cell["nci"] = value
                self.assert_blocked()

    def test_multiple_cells(self):
        self.enable_execution()
        self.payload["cells"].append(self.cell.copy())
        self.assert_blocked()

    def test_empty_cells(self):
        self.enable_execution()
        self.payload["cells"] = []
        self.assert_blocked()

    def test_invalid_power(self):
        self.enable_execution()

        for power in (-61, 51, True, False, -16.0, "-16", None):
            with self.subTest(power=power):
                self.cell["ssb_block_power_dbm"] = power
                self.assert_blocked()

    def test_valid_power_boundaries(self):
        self.enable_execution()

        for power in (-60, 0, 50):
            with self.subTest(power=power):
                self.cell["ssb_block_power_dbm"] = power
                self.assertTrue(self.node.handle_command(self.payload))

    def test_missing_power(self):
        self.enable_execution()
        del self.cell["ssb_block_power_dbm"]
        self.assert_blocked()

    def test_unexpected_cell_field(self):
        self.enable_execution()
        self.cell["unexpected"] = 1
        self.assert_blocked()

    def test_unexpected_command_field(self):
        self.enable_execution()
        self.payload["unexpected"] = 1
        self.assert_blocked()

    def test_ocudu_rejection(self):
        self.enable_execution()

        self.response["error"] = "Cell not found"
        self.ws.recv.return_value = json.dumps(self.response)

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_wrong_response_command(self):
        self.enable_execution()

        self.response["cmd"] = "ue_mcs_limits_set"
        self.ws.recv.return_value = json.dumps(self.response)

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_receive_timeout(self):
        self.enable_execution()

        self.ws.recv.side_effect = websocket.WebSocketTimeoutException(
            "Timed out"
        )

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_called_once()
        self.ws.send.assert_called_once()
        self.ws.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
