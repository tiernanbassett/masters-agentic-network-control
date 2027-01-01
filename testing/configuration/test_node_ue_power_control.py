import json
import os
import unittest
from unittest.mock import Mock, patch

import websocket
from node import SrsranNode


class TestNodeUEPowerControl(unittest.TestCase):

    def setUp(self):
        self.node = SrsranNode.__new__(SrsranNode)
        self.node.config = {
            "ocudu_ws_url": "ws://ocudu_gnb:8001"
        }

        self.payload = {
            "cmd": "ue_pusch_power_control_set",
            "rnti": 68,
            "target_sinr_db": 15,
        }

        self.response = {
            "cmd": "ue_pusch_power_control_set",
            "timestamp": "2027-01-01T16:00:00.000",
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
        os.environ["OCUDU_UE_POWER_EXECUTION_ENABLED"] = "true"

    def assert_blocked(self):
        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_control_registered(self):
        self.assertIn(
            "SET_UE_PUSCH_POWER_CONTROL",
            self.node.available_controls,
        )

    def test_valid_payload(self):
        command = self.node._prepare_ocudu_ue_power_command(
            self.payload
        )
        self.assertEqual(json.loads(command), self.payload)

    def test_disabled_by_default(self):
        self.assert_blocked()

    def test_explicitly_disabled(self):
        os.environ["OCUDU_UE_POWER_EXECUTION_ENABLED"] = "false"
        self.assert_blocked()

    def test_other_flags_cannot_enable_ue_power(self):
        for name in ("PRB", "MCS", "RRM", "SSB"):
            os.environ[f"OCUDU_{name}_EXECUTION_ENABLED"] = "true"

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

    def test_fractional_execution(self):
        self.enable_execution()
        self.payload["target_sinr_db"] = 12.5

        self.assertTrue(self.node.handle_command(self.payload))

        sent = json.loads(self.ws.send.call_args.args[0])
        self.assertEqual(sent["target_sinr_db"], 12.5)

    def test_restoration(self):
        self.enable_execution()
        self.payload["target_sinr_db"] = 10

        self.assertTrue(self.node.handle_command(self.payload))

        sent = json.loads(self.ws.send.call_args.args[0])
        self.assertEqual(sent, self.payload)

    def test_valid_boundaries(self):
        self.enable_execution()

        for target in (-5, 0, 30):
            with self.subTest(target=target):
                self.payload["target_sinr_db"] = target
                self.assertTrue(self.node.handle_command(self.payload))

    def test_invalid_targets(self):
        self.enable_execution()

        for target in (-5.1, 30.1, True, False, "15", None):
            with self.subTest(target=target):
                self.payload["target_sinr_db"] = target
                self.assert_blocked()

    def test_nonfinite_targets(self):
        self.enable_execution()

        for target in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(target=target):
                self.payload["target_sinr_db"] = target
                self.assert_blocked()

    def test_invalid_rnti(self):
        self.enable_execution()

        for value in (0, -1, 65520, True, 68.0, "68", None):
            with self.subTest(value=value):
                self.payload["rnti"] = value
                self.assert_blocked()

    def test_unapproved_ue(self):
        self.enable_execution()
        self.payload["rnti"] = 69
        self.assert_blocked()

    def test_missing_target(self):
        self.enable_execution()
        del self.payload["target_sinr_db"]
        self.assert_blocked()

    def test_missing_rnti(self):
        self.enable_execution()
        del self.payload["rnti"]
        self.assert_blocked()

    def test_unexpected_parameter(self):
        self.enable_execution()
        self.payload["max_dl_prbs"] = 25
        self.assert_blocked()

    def test_ocudu_rejection(self):
        self.enable_execution()
        self.response["error"] = "UE not found"
        self.ws.recv.return_value = json.dumps(self.response)

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_wrong_response_command(self):
        self.enable_execution()
        self.response["cmd"] = "ssb_set"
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

    def test_invalid_json_response(self):
        self.enable_execution()
        self.ws.recv.return_value = "invalid JSON"

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
