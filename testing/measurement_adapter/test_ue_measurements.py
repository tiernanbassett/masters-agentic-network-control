import unittest
from unittest.mock import Mock

from ai_nn_controller.network_nodes.srsran_node.node import SrsranNode


class TestUeMeasurements(unittest.TestCase):

    def setUp(self):
        self.node = Mock(spec=SrsranNode)

    def retrieve(self, rows):
        self.node._query_sql.return_value = rows
        return SrsranNode._get_ue_measurements(self.node)

    def test_measurement_mapping(self):
        result = self.retrieve([{
            "pci": 1,
            "rnti": 68,
            "dl_brate": 58680000,
            "ul_brate": 25310000,
            "dl_mcs": 28,
            "ul_mcs": 20,
            "cqi": 15,
            "dl_ri": 1,
            "bsr": 1000,
            "dl_bs": 2000,
            "pusch_snr_db": 20.5,
            "pucch_snr_db": 18.5,
        }])

        expected = {
            "ue_pci": 1,
            "rnti": 68,
            "dl_bitrate": 58680000,
            "ul_bitrate": 25310000,
            "dl_mcs": 28,
            "ul_mcs": 20,
            "cqi": 15,
            "ri": 1,
            "bsr": 1000,
            "dl_bs": 2000,
            "pusch_snr_db": 20.5,
            "pucch_snr_db": 18.5,
        }

        self.assertEqual(result, expected)

    def test_bler_calculation(self):
        result = self.retrieve([{
            "dl_nof_ok": 90,
            "dl_nof_nok": 10,
            "ul_nof_ok": 75,
            "ul_nof_nok": 25,
        }])

        self.assertAlmostEqual(result["dl_bler"], 0.1)
        self.assertAlmostEqual(result["ul_bler"], 0.25)

    def test_zero_bler(self):
        result = self.retrieve([{
            "dl_nof_ok": 100,
            "dl_nof_nok": 0,
        }])

        self.assertEqual(result["dl_bler"], 0.0)

    def test_total_transmission_failure(self):
        result = self.retrieve([{
            "dl_nof_ok": 0,
            "dl_nof_nok": 100,
        }])

        self.assertEqual(result["dl_bler"], 1.0)

    def test_no_transmissions(self):
        result = self.retrieve([{
            "dl_nof_ok": 0,
            "dl_nof_nok": 0,
        }])

        self.assertNotIn("dl_bler", result)

    def test_negative_transmission_count(self):
        result = self.retrieve([{
            "dl_nof_ok": 100,
            "dl_nof_nok": -1,
        }])

        self.assertNotIn("dl_bler", result)

    def test_zero_bitrate(self):
        result = self.retrieve([{
            "dl_brate": 0,
            "ul_brate": 0,
        }])

        self.assertEqual(result["dl_bitrate"], 0)
        self.assertEqual(result["ul_bitrate"], 0)

    def test_invalid_cqi(self):
        for cqi in (-1, 16):
            with self.subTest(cqi=cqi):
                result = self.retrieve([{"cqi": cqi}])
                self.assertNotIn("cqi", result)

    def test_zero_cqi(self):
        result = self.retrieve([{"cqi": 0}])
        self.assertEqual(result["cqi"], 0)

    def test_missing_measurements(self):
        result = self.retrieve([{
            "dl_brate": None,
            "dl_nof_ok": 100,
            "dl_nof_nok": None,
            "cqi": None,
        }])

        self.assertNotIn("dl_bitrate", result)
        self.assertNotIn("dl_bler", result)
        self.assertNotIn("cqi", result)

    def test_hexadecimal_rnti(self):
        result = self.retrieve([{"rnti": "0x44"}])
        self.assertEqual(result["rnti"], 68)

    def test_empty_response(self):
        self.assertEqual(self.retrieve([]), {})

    def test_database_failure(self):
        self.node._query_sql.side_effect = TimeoutError(
            "Database unavailable"
        )

        with self.assertRaises(TimeoutError):
            SrsranNode._get_ue_measurements(self.node)

    def test_measurement_registration(self):
        for field in ("pci", "ue_pci", "dl_bs", "cqi"):
            self.assertIn(
                field, SrsranNode.available_measurements
            )
    
    def test_source_timestamp_preserved(self):
        timestamp = "2026-12-15T15:20:00.123456Z"

        result = self.retrieve([{
            "time": timestamp,
            "rnti": 68,
            "dl_brate": 58680000,
        }])

        self.assertEqual(result["ue_timestamp"], timestamp)

    def test_missing_source_timestamp(self):
        result = self.retrieve([{"rnti": 68}])

        self.assertNotIn("ue_timestamp", result)


if __name__ == "__main__":
    unittest.main()