import unittest
from unittest.mock import patch

from runtime_rrm_policy import set_rrm_policy


class TestRuntimeRRMPolicy(unittest.TestCase):

    def setUp(self):
        patcher = patch("runtime_rrm_policy.send_command")
        self.send = patcher.start()
        self.addCleanup(patcher.stop)

    def check_invalid(self, **kwargs):
        with self.assertRaises(ValueError):
            set_rrm_policy(**kwargs)

        self.send.assert_not_called()

    def test_default_configuration(self):
        set_rrm_policy()

        self.send.assert_called_once_with({
            "cmd": "rrm_policy_ratio_set",
            "policies": {
                "resourceType": "PRB",
                "rRMPolicyMemberList": [
                    {"plmn": "00101", "sst": 1}
                ],
                "min_prb_policy_ratio": 0,
                "max_prb_policy_ratio": 100,
                "dedicated_ratio": 0,
            },
        })

    def test_restricted_configuration(self):
        set_rrm_policy(min_ratio=10, max_ratio=50)

        policies = self.send.call_args.args[0]["policies"]

        self.assertEqual(policies["min_prb_policy_ratio"], 10)
        self.assertEqual(policies["max_prb_policy_ratio"], 50)

    def test_explicit_sd_zero(self):
        set_rrm_policy(sd=0)

        policies = self.send.call_args.args[0]["policies"]
        member = policies["rRMPolicyMemberList"][0]

        self.assertEqual(member["sd"], 0)

    def test_valid_sd(self):
        set_rrm_policy(sd=42)

        policies = self.send.call_args.args[0]["policies"]
        member = policies["rRMPolicyMemberList"][0]

        self.assertEqual(member["sd"], 42)

    def test_equal_ratios(self):
        set_rrm_policy(min_ratio=50, max_ratio=50)
        self.send.assert_called_once()

    def test_minimum_max_ratio(self):
        set_rrm_policy(max_ratio=1)
        self.send.assert_called_once()

    def test_invalid_plmn(self):
        self.check_invalid(plmn="ABCDE")

    def test_short_plmn(self):
        self.check_invalid(plmn="001")

    def test_invalid_sst(self):
        self.check_invalid(sst=256)

    def test_negative_sst(self):
        self.check_invalid(sst=-1)

    def test_invalid_sd(self):
        self.check_invalid(sd=16777216)

    def test_reserved_sd(self):
        self.check_invalid(sd=16777215)

    def test_negative_sd(self):
        self.check_invalid(sd=-1)

    def test_negative_minimum(self):
        self.check_invalid(min_ratio=-1)

    def test_maximum_above_100(self):
        self.check_invalid(max_ratio=101)

    def test_zero_maximum(self):
        self.check_invalid(max_ratio=0)

    def test_minimum_exceeds_maximum(self):
        self.check_invalid(min_ratio=80, max_ratio=50)

    def test_boolean_ratio(self):
        self.check_invalid(max_ratio=True)

    def test_float_ratio(self):
        self.check_invalid(max_ratio=50.5)

    def test_boolean_sst(self):
        self.check_invalid(sst=True)


if __name__ == "__main__":
    unittest.main()
