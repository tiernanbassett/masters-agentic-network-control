import json
import os
import unittest
from unittest.mock import Mock, patch

import websocket
from node import SrsranNode


class TestNodeRRMPolicy(unittest.TestCase):

    def setUp(self):
        self.node = SrsranNode.__new__(SrsranNode)
        self.node.config = {
            "ocudu_ws_url": "ws://ocudu_gnb:8001"
        }

        self.member = {
            "plmn": "00101",
            "sst": 1,
        }

        self.policies = {
            "resourceType": "PRB",
            "rRMPolicyMemberList": [self.member],
            "min_prb_policy_ratio": 0,
            "max_prb_policy_ratio": 50,
            "dedicated_ratio": 0,
        }

        self.payload = {
            "cmd": "rrm_policy_ratio_set",
            "policies": self.policies,
        }

        self.response = {
            "cmd": "rrm_policy_ratio_set",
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
        os.environ["OCUDU_RRM_EXECUTION_ENABLED"] = "true"

    def assert_blocked(self):
        self.assertFalse(self.node.handle_command(self.payload))
        self.connect.assert_not_called()

    def test_control_registered(self):
        self.assertIn("SET_RRM_POLICY", self.node.available_controls)

    def test_valid_payload(self):
        command = self.node._prepare_ocudu_rrm_command(self.payload)
        self.assertEqual(json.loads(command), self.payload)

    def test_execution_disabled_by_default(self):
        self.assert_blocked()

    def test_execution_explicitly_disabled(self):
        os.environ["OCUDU_RRM_EXECUTION_ENABLED"] = "false"
        self.assert_blocked()

    def test_prb_flag_cannot_enable_rrm(self):
        os.environ["OCUDU_PRB_EXECUTION_ENABLED"] = "true"
        self.assert_blocked()

    def test_mcs_flag_cannot_enable_rrm(self):
        os.environ["OCUDU_MCS_EXECUTION_ENABLED"] = "true"
        self.assert_blocked()

    def test_rrm_flag_cannot_enable_prb(self):
        self.enable_execution()

        payload = {
            "cmd": "ue_prb_limits_set",
            "rnti": 68,
            "max_dl_prbs": 25,
        }

        self.assertFalse(self.node.handle_command(payload))
        self.connect.assert_not_called()

    def test_rrm_flag_cannot_enable_mcs(self):
        self.enable_execution()

        payload = {
            "cmd": "ue_mcs_limits_set",
            "rnti": 68,
            "max_dl_mcs": 18,
        }

        self.assertFalse(self.node.handle_command(payload))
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

    def test_restoration(self):
        self.enable_execution()
        self.policies["max_prb_policy_ratio"] = 100

        self.assertTrue(self.node.handle_command(self.payload))

        sent = json.loads(self.ws.send.call_args.args[0])
        self.assertEqual(sent, self.payload)

    def test_wrong_plmn(self):
        self.enable_execution()
        self.member["plmn"] = "00102"
        self.assert_blocked()

    def test_wrong_sst(self):
        self.enable_execution()
        self.member["sst"] = 2
        self.assert_blocked()

    def test_boolean_sst(self):
        self.enable_execution()
        self.member["sst"] = True
        self.assert_blocked()

    def test_explicit_sd_zero_blocked(self):
        self.enable_execution()
        self.member["sd"] = 0
        self.assert_blocked()

    def test_unapproved_sd(self):
        self.enable_execution()
        self.member["sd"] = 42
        self.assert_blocked()

    def test_multiple_slices(self):
        self.enable_execution()
        self.policies["rRMPolicyMemberList"].append(self.member.copy())
        self.assert_blocked()

    def test_empty_slice_list(self):
        self.enable_execution()
        self.policies["rRMPolicyMemberList"] = []
        self.assert_blocked()

    def test_invalid_resource_type(self):
        self.enable_execution()
        self.policies["resourceType"] = "OTHER"
        self.assert_blocked()

    def test_invalid_minimum_ratio(self):
        self.enable_execution()

        for value in (-1, 101, True, 10.0, "10", None):
            with self.subTest(value=value):
                self.policies["min_prb_policy_ratio"] = value
                self.assert_blocked()

    def test_invalid_maximum_ratio(self):
        self.enable_execution()

        for value in (0, -1, 101, True, 50.0, "50", None):
            with self.subTest(value=value):
                self.policies["max_prb_policy_ratio"] = value
                self.assert_blocked()

    def test_minimum_exceeds_maximum(self):
        self.enable_execution()
        self.policies["min_prb_policy_ratio"] = 60
        self.assert_blocked()

    def test_invalid_dedicated_ratio(self):
        self.enable_execution()

        for value in (1, 50, -1, False, 0.0, None):
            with self.subTest(value=value):
                self.policies["dedicated_ratio"] = value
                self.assert_blocked()

    def test_unexpected_policy_parameter(self):
        self.enable_execution()
        self.policies["unexpected"] = 1
        self.assert_blocked()

    def test_unexpected_command_parameter(self):
        self.enable_execution()
        self.payload["unexpected"] = 1
        self.assert_blocked()

    def test_missing_policy_parameter(self):
        self.enable_execution()
        del self.policies["max_prb_policy_ratio"]
        self.assert_blocked()

    def test_ocudu_rejection(self):
        self.enable_execution()
        self.response["error"] = "Slice not found"
        self.ws.recv.return_value = json.dumps(self.response)

        self.assertFalse(self.node.handle_command(self.payload))
        self.ws.close.assert_called_once()

    def test_wrong_response_command(self):
        self.enable_execution()
        self.response["cmd"] = "ue_prb_limits_set"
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
