import io
import unittest
from threading import Lock
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ai_nn_controller.network_nodes.srsran_node import node as node_module
from ai_nn_controller.network_nodes.srsran_node.node import SrsranNode


class TestMeasurementPolling(unittest.TestCase):

    def setUp(self):
        self.node = SimpleNamespace(
            _query_sql=Mock(),
            _metrics_lock=Lock(),
            _latest_metrics={"old_measurement": 1},
            _poll_interval=1,
        )
        self.node._get_ue_measurements = (
            lambda: SrsranNode._get_ue_measurements(self.node)
        )

    def poll_once(self):
        with patch.object(
            node_module, "sleep", side_effect=StopIteration
        ):
            with self.assertRaises(StopIteration):
                SrsranNode._poll_influxdb(self.node)

        return self.node._latest_metrics

    def test_complete_measurement_poll(self):
        timestamp = "2026-12-16T14:50:00Z"

        self.node._query_sql.side_effect = [
            [{
                "time": timestamp,
                "pci": 1,
                "average_latency": 20,
            }],
            [{
                "time": timestamp,
                "du_high_mac_dl_0_cpu_usage_percent": 5,
                "du_high_mac_dl_0_average_latency_us": 10,
            }],
            [{
                "time": timestamp,
                "rnti": 68,
                "dl_brate": 58682304,
            }],
        ]

        result = self.poll_once()

        self.assertEqual(result["cell_timestamp"], timestamp)
        self.assertEqual(result["du_timestamp"], timestamp)
        self.assertEqual(result["ue_timestamp"], timestamp)
        self.assertEqual(result["pci"], 1)
        self.assertEqual(result["cell_average_latency"], 20)
        self.assertEqual(
            result["du_high_mac_dl_0_cpu_usage_percent"], 5
        )
        self.assertEqual(
            result["du_high_mac_dl_0_average_latency_us"], 10
        )
        self.assertEqual(result["rnti"], 68)
        self.assertEqual(result["dl_bitrate"], 58682304)
        self.assertNotIn("old_measurement", result)

    def test_empty_poll_clears_previous_measurements(self):
        self.node._query_sql.side_effect = [[], [], []]
        self.assertEqual(self.poll_once(), {})

    def test_failed_poll_clears_previous_measurements(self):
        self.node._query_sql.side_effect = TimeoutError(
            "Database unavailable"
        )
        self.assertEqual(self.poll_once(), {})

    def test_database_timestamp_normalisation(self):
        self.node._influx_url = "http://influxdb:8081"
        self.node._influx_bucket = "ocudu"

        response = io.BytesIO(
            b'[{"time":"2026-12-16T15:09:21.645"},'
            b'{"time":"2026-12-16T15:09:21.645Z"},'
            b'{"time":"invalid"},{}]'
        )

        with patch.object(
            node_module, "urlopen", return_value=response
        ):
            result = SrsranNode._query_sql(
                self.node, "SELECT time FROM ue"
            )

        self.assertEqual(
            result[0]["time"], "2026-12-16T15:09:21.645Z"
        )
        self.assertEqual(
            result[1]["time"], "2026-12-16T15:09:21.645Z"
        )
        self.assertEqual(result[2]["time"], "invalid")
        self.assertNotIn("time", result[3])


if __name__ == "__main__":
    unittest.main()
