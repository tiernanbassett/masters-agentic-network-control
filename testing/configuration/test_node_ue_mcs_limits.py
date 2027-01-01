import json
import os
import unittest
from unittest.mock import Mock, patch

import websocket
from node import SrsranNode


class TestNodeUEMCSLimits(unittest.TestCase):

    def setUp(self):
        self.node = SrsranNode.__new__(SrsranNode)
        self.node.config = {
            "ocudu_ws_url": "ws://ocudu_gnb:8001"
        }

        self.payload = {
            "cmd": "ue_mcs_limits_set",
            "rnti": 68,
            "max_dl_mcs": 18,
            "max_ul_mcs": 15,
        }

        self.response = {
            "cmd": "ue_mcs_limits_set",
            "timestamp": "2027-01-01T14:00:00.000",
        }

        self.env_patch = patch.dict(os.environ, {}, clear=True)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

        self.ws_patch = patch("node.websocket.create_connection")
        self.connect = self.ws_patch.start()
        self.addCleanup(self.ws_patch.stop)

        self.ws = Mock()
        self.connect.return_value = self.ws
        self.ws.recv.return_value = json.dumps(self.response)

    def enable_execution(self):
        os.environ["OCUDU_MCS_EXECUTION_ENABLED"] = "true"

    def test_control_registered(self):
        self.assertIn(
            "SET_UE_MCS_LIMITS",
            self.node.available_controls,
        )

    def test_rrm_control_preserved(self):
        self.assertIn(
            "SET_RRM_POLICY",
            self.node.available_controls,
        )

    def test_valid_payload(self):
        command = self.node._prepare_ocudu_mcs_command(self.payload)
        self.assertEqual(json.loads(command), self.payload)

    def test_downlink_only(self):
        del self.payload["max_ul_mcs"]
        command = self.node._prepare_ocudu_mcs_command(self.payload)
        self.assertEqual(json.loads(command), self.payload)

    def test_uplink_only(self):
        del self.payload["max_dl_mcs"]
        command = self.node._prepare_ocudu_mcs_command(self.payload)
        self.assertEqual(json.loads(command), self.payload)

    def test_invalid_rnti(self):
        self.enable_execution()

        for value in (0, -1, 65520, True, 68.0, "68", None):
            with self.subTest(value=value):
                self.payload["rnti"] = value
                self.assertFalse(self.node.handle_command(self.payload))

        self.connect.assert_not_called()

    def test_unapproved_ue(self):
        self.enable_execution()
        self.payload["rnti"] = 69

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_invalid_limits(self):
        self.enable_execution()

        for field in ("max_dl_mcs", "max_ul_mcs"):
            for value in (-1, 29, True, 18.0, "18", None):
                with self.subTest(field=field, value=value):
                    payload = self.payload.copy()
                    payload[field] = value

                    self.assertFalse(
                        self.node.handle_command(payload)
                    )

        self.connect.assert_not_called()

    def test_missing_limits(self):
        self.enable_execution()
        del self.payload["max_dl_mcs"]
        del self.payload["max_ul_mcs"]

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_unexpected_fields(self):
        self.enable_execution()
        self.payload["unexpected"] = 10

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_unsupported_command(self):
        self.enable_execution()
        self.payload["cmd"] = "unsupported_command"

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_invalid_payload_type(self):
        self.enable_execution()

        for payload in (None, [], "invalid", 123):
            with self.subTest(payload=payload):
                self.assertFalse(self.node.handle_command(payload))

        self.connect.assert_not_called()

    def test_execution_disabled_by_default(self):
        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_execution_explicitly_disabled(self):
        os.environ["OCUDU_MCS_EXECUTION_ENABLED"] = "false"

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_invalid_execution_flag(self):
        for value in ("1", "yes", "TRUE", "True", ""):
            with self.subTest(value=value):
                os.environ["OCUDU_MCS_EXECUTION_ENABLED"] = value
                self.assertFalse(self.node.handle_command(self.payload))

        self.connect.assert_not_called()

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

    def test_websocket_url_override(self):
        self.enable_execution()
        os.environ["OCUDU_WS_URL"] = "ws://10.53.1.3:8001"

        self.assertTrue(self.node.handle_command(self.payload))

        self.connect.assert_called_once_with(
            "ws://10.53.1.3:8001",
            timeout=5,
        )

    def test_restore_original_limit(self):
        self.enable_execution()
        self.payload["max_dl_mcs"] = 28
        del self.payload["max_ul_mcs"]

        self.assertTrue(self.node.handle_command(self.payload))

        sent = json.loads(self.ws.send.call_args.args[0])

        self.assertEqual(
            sent,
            {
                "cmd": "ue_mcs_limits_set",
                "rnti": 68,
                "max_dl_mcs": 28,
            },
        )

    def test_ocudu_rejection(self):
        self.enable_execution()
        self.response["error"] = "UE not found"
        self.ws.recv.return_value = json.dumps(self.response)

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_wrong_response_command(self):
        self.enable_execution()
        self.response["cmd"] = "rrm_policy_ratio_set"
        self.ws.recv.return_value = json.dumps(self.response)

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_missing_timestamp(self):
        self.enable_execution()
        del self.response["timestamp"]
        self.ws.recv.return_value = json.dumps(self.response)

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_invalid_json_response(self):
        self.enable_execution()
        self.ws.recv.return_value = "invalid JSON"

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_invalid_response_type(self):
        self.enable_execution()
        self.ws.recv.return_value = json.dumps([])

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_connection_failure(self):
        self.enable_execution()
        self.connect.side_effect = ConnectionRefusedError()

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_called_once()
        self.ws.send.assert_not_called()

    def test_receive_timeout(self):
        self.enable_execution()
        self.ws.recv.side_effect = websocket.WebSocketTimeoutException(
            "Timed out"
        )

        self.assertFalse(self.node.handle_command(self.payload))

        self.ws.send.assert_called_once()
        self.ws.close.assert_called_once()
        self.connect.assert_called_once()

    def test_send_failure(self):
        self.enable_execution()
        self.ws.send.side_effect = websocket.WebSocketException(
            "Send failed"
        )

        self.assertFalse(self.node.handle_command(self.payload))

        self.ws.close.assert_called_once()
        self.ws.recv.assert_not_called()

    def test_zero_mcs_execution(self):
        self.enable_execution()

        self.payload["max_dl_mcs"] = 0
        self.payload["max_ul_mcs"] = 0

        self.assertTrue(self.node.handle_command(self.payload))

        sent = json.loads(self.ws.send.call_args.args[0])
        self.assertEqual(sent, self.payload)

    def test_prb_execution_flag_cannot_enable_mcs(self):
        os.environ["OCUDU_PRB_EXECUTION_ENABLED"] = "true"

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_mcs_execution_flag_cannot_enable_prb(self):
        self.enable_execution()

        payload = {
            "cmd": "ue_prb_limits_set",
            "rnti": 68,
            "max_dl_prbs": 25,
        }

        self.assertFalse(self.node.handle_command(payload))
        self.connect.assert_not_called()

    def test_prb_parameters_rejected(self):
        self.enable_execution()

        self.payload["max_dl_prbs"] = 25

        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_prb_control_preserved(self):
        self.assertIn(
            "SET_UE_PRB_LIMITS",
            self.node.available_controls,
        )

    def test_rrm_execution_remains_disabled(self):
        self.enable_execution()

        payload = {
            "cmd": "rrm_policy_ratio_set",
            "policies": {
                "resourceType": "PRB",
                "rRMPolicyMemberList": [
                    {"plmn": "00101", "sst": 1, "sd": 0}
                ],
                "min_prb_policy_ratio": 10,
                "max_prb_policy_ratio": 70,
                "dedicated_ratio": 0,
            },
        }

        self.assertFalse(self.node.handle_command(payload))
        self.connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
