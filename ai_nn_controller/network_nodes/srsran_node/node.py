# Copyright (c) 2026 Trinity College Dublin
#
# This file is dual-licensed:
# - under the AGPL (see LICENSE)
# - under a commercial licence (contact infoknex@tcd.ie)

"""srsRAN Network Node for ai_nn_controller.

Polls InfluxDB for the latest srsRAN metrics (same data source Grafana
uses) and forwards them as measurements through the ai_nn_controller message bus.

Validates OCUDU configuration commands received through AI-NNC.
Live configuration execution is disabled by default.
"""

from controlled_entity import ControlledEntity, node, NodeRunner
import threading
import time
from time import sleep
import json
import math
from urllib.request import Request, urlopen
import os
import websocket
import re


@node(name="srsRAN")
class SrsranNode(ControlledEntity):
    available_measurements = [
        "session_id",
        "cell_timestamp",
        "du_timestamp",
        "ue_timestamp",

        # OCUDU cell and DU metrics
        "cell_average_latency",
        "du_high_mac_dl_0_cpu_usage_percent",
        "du_high_mac_dl_0_average_latency_us",

        # UE-level metrics (from ue_info measurement)
        "pci",
        "ue_pci",
        "rnti",
        "dl_bitrate",
        "ul_bitrate",
        "dl_bler",
        "ul_bler",
        "dl_mcs",
        "ul_mcs",
        "dl_nof_ok",
        "dl_nof_nok",
        "ul_nof_ok",
        "ul_nof_nok",
        "bsr",
        "dl_bs",
        "cqi",
        "ri",
        "ul_snr",
        "pusch_snr_db",
        "pucch_snr_db",
        # System-level metrics (from app_resource_usage measurement)
        "cpu_usage_percent",
        "memory_usage_MB",
        "power_consumption_Watts",
    ]
    available_controls = [
        "SET_RRM_POLICY",
        "SET_UE_PRB_LIMITS",
        "SET_UE_MCS_LIMITS",
        "SET_SSB_POWER",
        "SET_UE_PUSCH_POWER_CONTROL",
    ]
    measurement_interval = 1.0

    def setup(self):
        """Start InfluxDB poller thread."""
        self._latest_metrics = {}
        self._metrics_lock = threading.Lock()

        self._influx_url = self.config.get("influxdb_url", "http://influxdb:8086")
        self._influx_token = os.environ.get("INFLUXDB_TOKEN") or self.config.get("influxdb_token", "")
        self._influx_org = self.config.get("influxdb_org", "srs")
        self._influx_bucket = self.config.get("influxdb_bucket", "srsran")
        self._poll_interval = int(self.config.get("poll_interval", 1))

        thread = threading.Thread(target=self._poll_influxdb, daemon=True)
        thread.start()
        print(f"[srsRAN] InfluxDB poller started: {self._influx_url} bucket={self._influx_bucket}", flush=True)

    def _query_sql(self, sql):
        """Query OCUDU's InfluxDB 3 database using SQL."""
        payload = json.dumps({
            "db": self._influx_bucket,
            "q": sql,
            "format": "json",
        }).encode("utf-8")

        request = Request(
            f"{self._influx_url}/api/v3/query_sql",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urlopen(request, timeout=5) as response:
            rows = json.load(response)

        for row in rows:
            timestamp = row.get("time")

            if isinstance(timestamp, str) and re.fullmatch(
                r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?",
                timestamp,
            ):
                row["time"] = timestamp + "Z"

        return rows

    def _get_ue_measurements(self):
        """Retrieve the latest single-UE scheduler measurements."""

        ue_rows = self._query_sql(
            "SELECT * FROM ue "
            "WHERE time >= now() - INTERVAL '30 seconds' "
            "ORDER BY time DESC LIMIT 1"
        )

        if not ue_rows:
            return {}

        ue = ue_rows[0]
        measurements = {}
        if ue.get("time") is not None:
            measurements["ue_timestamp"] = ue["time"]

        field_mapping = {
            "pci": "ue_pci",
            "rnti": "rnti",
            "dl_brate": "dl_bitrate",
            "ul_brate": "ul_bitrate",
            "dl_mcs": "dl_mcs",
            "ul_mcs": "ul_mcs",
            "dl_nof_ok": "dl_nof_ok",
            "dl_nof_nok": "dl_nof_nok",
            "ul_nof_ok": "ul_nof_ok",
            "ul_nof_nok": "ul_nof_nok",
            "bsr": "bsr",
            "dl_bs": "dl_bs",
            "cqi": "cqi",
            "dl_ri": "ri",
            "pusch_snr_db": "pusch_snr_db",
            "pucch_snr_db": "pucch_snr_db",
        }

        for source, target in field_mapping.items():
            value = ue.get(source)

            if value is not None:
                if source == "rnti" and isinstance(value, str):
                    value = int(value, 16) if value.lower().startswith("0x") else int(value)

                measurements[target] = float(value)

        # Remove unavailable or invalid CQI values.
        cqi = measurements.get("cqi")

        if cqi is not None and not 0 <= cqi <= 15:
            measurements.pop("cqi")

        # Derive block error ratios from report counters.
        for direction in ("dl", "ul"):
            ok = measurements.get(f"{direction}_nof_ok")
            nok = measurements.get(f"{direction}_nof_nok")

            if ok is not None and nok is not None:
                total = ok + nok

                if ok >= 0 and nok >= 0 and total > 0:
                    measurements[f"{direction}_bler"] = nok / total

        return measurements

    def _poll_influxdb(self):
        """Poll OCUDU cell and DU measurements from InfluxDB 3."""
        while True:
            try:
                measurements = {}

                # Get the latest cell measurements
                cell_rows = self._query_sql(
                    "SELECT time, pci, average_latency FROM cell "
                    "WHERE time >= now() - INTERVAL '30 seconds' "
                    "ORDER BY time DESC LIMIT 1"
                )

                if cell_rows:
                    cell = cell_rows[0]
                    if cell.get("time") is not None:
                        measurements["cell_timestamp"] = cell["time"]

                    if cell.get("pci") is not None:
                        measurements["pci"] = float(cell["pci"])

                    if cell.get("average_latency") is not None:
                        measurements["cell_average_latency"] = float(
                            cell["average_latency"]
                        )

                # Get the latest MAC performance measurements
                du_rows = self._query_sql(
                    "SELECT time, du_high_mac_dl_0_cpu_usage_percent, "
                    "du_high_mac_dl_0_average_latency_us "
                    "FROM du "
                    "WHERE time >= now() - INTERVAL '30 seconds' "
                    "AND du_high_mac_dl_0_cpu_usage_percent IS NOT NULL "
                    "ORDER BY time DESC LIMIT 1"
                )

                if du_rows:
                    du = du_rows[0]
                    if du.get("time") is not None:
                        measurements["du_timestamp"] = du["time"]
                    for field in [
                        "du_high_mac_dl_0_cpu_usage_percent",
                        "du_high_mac_dl_0_average_latency_us",
                    ]:
                        if du.get(field) is not None:
                            measurements[field] = float(du[field])

                # Retrieve the latest UE measurements.
                try:
                    ue_measurements = self._get_ue_measurements()
                    measurements.update(ue_measurements)

                except Exception as e:
                    print(
                        f"[InfluxDB] Error retrieving UE measurements: {e}",
                        flush=True,
                    )

                # Store the latest observation
                with self._metrics_lock:
                    self._latest_metrics = measurements

                if measurements:
                    print(f"[InfluxDB] Fetched {len(measurements)} fields", flush=True)
                else:
                    print("[InfluxDB] No recent OCUDU measurements", flush=True)

            except Exception as e:
                with self._metrics_lock:
                    self._latest_metrics = {}
                print(f"[InfluxDB] Error polling: {e}", flush=True)

            sleep(self._poll_interval)

    def poll_measurements(self):
        with self._metrics_lock:
            current = dict(self._latest_metrics)

        if current:
            current["session_id"] = f"session_{self.config['node_id']}_{int(time.time())}"
            return current
        return None


    def _send_ocudu_readonly_command(self, command):
        """Send a read-only command to OCUDU over WebSocket."""

        if command not in ("help", "version"):
            raise ValueError("Only read-only OCUDU commands are permitted")

        url = self.config.get("ocudu_ws_url", "ws://ocudu_gnb:8001")

        ws = websocket.create_connection(url, timeout=5)

        try:
            ws.send(json.dumps({"cmd": command}))
            response = json.loads(ws.recv())
        finally:
            ws.close()

        if not isinstance(response, dict):
            raise ValueError("Invalid OCUDU response")

        if response.get("cmd") != command or "result" not in response:
            raise ValueError("Unexpected OCUDU response")

        return response


    def _prepare_ocudu_prb_command(self, payload):
        """Validate and serialise a UE PRB configuration command."""

        if not isinstance(payload, dict):
            raise ValueError("Invalid PRB command payload")

        allowed_fields = {
            "cmd",
            "rnti",
            "max_dl_prbs",
            "max_ul_prbs",
        }

        if set(payload) - allowed_fields:
            raise ValueError("Unexpected PRB command fields")

        if payload.get("cmd") != "ue_prb_limits_set":
            raise ValueError("Unsupported OCUDU command")

        rnti = payload.get("rnti")

        if type(rnti) is not int or not 1 <= rnti <= 65519:
            raise ValueError("Invalid C-RNTI")

        if "max_dl_prbs" not in payload and "max_ul_prbs" not in payload:
            raise ValueError("At least one PRB limit must be provided")

        for field in ("max_dl_prbs", "max_ul_prbs"):
            if field in payload:
                limit = payload[field]

                if type(limit) is not int or not 1 <= limit <= 275:
                    raise ValueError(
                        f"{field} must be an integer between 1 and 275"
                    )

        return json.dumps(payload)

    def _prepare_ocudu_mcs_command(self, payload):
        """Validate and serialise a UE MCS configuration command."""

        if not isinstance(payload, dict):
            raise ValueError("Invalid MCS command payload")

        allowed_fields = {
            "cmd",
            "rnti",
            "max_dl_mcs",
            "max_ul_mcs",
        }

        if set(payload) - allowed_fields:
            raise ValueError("Unexpected MCS command fields")

        if payload.get("cmd") != "ue_mcs_limits_set":
            raise ValueError("Unsupported OCUDU command")

        rnti = payload.get("rnti")

        if type(rnti) is not int or not 1 <= rnti <= 65519:
            raise ValueError("Invalid C-RNTI")

        if "max_dl_mcs" not in payload and "max_ul_mcs" not in payload:
            raise ValueError("At least one MCS limit must be provided")

        for field in ("max_dl_mcs", "max_ul_mcs"):
            if field in payload:
                limit = payload[field]

                if type(limit) is not int or not 0 <= limit <= 28:
                    raise ValueError(
                        f"{field} must be an integer between 0 and 28"
                    )

        return json.dumps(payload)

    def _send_ocudu_configuration_command(self, payload):
        """Validate, authorise and send a supported configuration command."""

        if not isinstance(payload, dict):
            raise ValueError("Invalid configuration payload")

        name = payload.get("cmd")

        if name == "ue_prb_limits_set":
            command = self._prepare_ocudu_prb_command(payload)
            execution_flag = "OCUDU_PRB_EXECUTION_ENABLED"

        elif name == "ue_mcs_limits_set":
            command = self._prepare_ocudu_mcs_command(payload)
            execution_flag = "OCUDU_MCS_EXECUTION_ENABLED"

        elif name == "rrm_policy_ratio_set":
            command = self._prepare_ocudu_rrm_command(payload)
            execution_flag = "OCUDU_RRM_EXECUTION_ENABLED"

        elif name == "ssb_set":
            command = self._prepare_ocudu_ssb_command(payload)
            execution_flag = "OCUDU_SSB_EXECUTION_ENABLED"

        elif name == "ue_pusch_power_control_set":
            command = self._prepare_ocudu_ue_power_command(payload)
            execution_flag = "OCUDU_UE_POWER_EXECUTION_ENABLED"

        else:
            raise ValueError("Unsupported OCUDU configuration command")

        # UE-specific controls are restricted to the simulated test UE.
        if name in (
            "ue_prb_limits_set",
            "ue_mcs_limits_set",
            "ue_pusch_power_control_set",
        ):
            if payload["rnti"] != 68:
                raise PermissionError("UE is outside the testbed allowlist")

        if os.environ.get(execution_flag) != "true":
            raise PermissionError(f"Live execution disabled for {name}")

        url = os.environ.get("OCUDU_WS_URL") or self.config.get(
            "ocudu_ws_url", "ws://ocudu_gnb:8001"
        )

        ws = websocket.create_connection(url, timeout=5)

        try:
            ws.send(command)
            response = json.loads(ws.recv())
        finally:
            ws.close()

        if not isinstance(response, dict):
            raise ValueError("Invalid OCUDU response")

        if response.get("cmd") != name:
            raise ValueError("Unexpected OCUDU response command")

        if "error" in response:
            raise RuntimeError(
                f"OCUDU rejected command: {response['error']}"
            )

        timestamp = response.get("timestamp")

        if not isinstance(timestamp, str) or not timestamp.strip():
            raise ValueError("Missing or invalid OCUDU timestamp")

        return response

    def _prepare_ocudu_ue_power_command(self, payload):
        """Validate and serialise UE PUSCH target SINR configuration."""

        if not isinstance(payload, dict):
            raise ValueError("Invalid UE power command payload")

        required = {"cmd", "rnti", "target_sinr_db"}

        if set(payload) != required:
            raise ValueError("Unexpected UE power command fields")

        if payload["cmd"] != "ue_pusch_power_control_set":
            raise ValueError("Unsupported OCUDU command")

        rnti = payload["rnti"]
        target = payload["target_sinr_db"]

        if type(rnti) is not int or not 1 <= rnti <= 65519:
            raise ValueError("Invalid C-RNTI")

        if (
            type(target) not in (int, float)
            or not -5 <= target <= 30
            or not math.isfinite(target)
        ):
            raise ValueError("Target SINR must be between -5 and 30 dB")

        return json.dumps(payload, allow_nan=False)

    def _prepare_ocudu_ssb_command(self, payload):
        """Validate SSB power and restrict execution to the test cell."""

        if not isinstance(payload, dict):
            raise ValueError("Invalid SSB command payload")

        if set(payload) != {"cmd", "cells"}:
            raise ValueError("Unexpected SSB command fields")

        if payload["cmd"] != "ssb_set":
            raise ValueError("Unsupported OCUDU command")

        cells = payload["cells"]

        if not isinstance(cells, list) or len(cells) != 1:
            raise ValueError("Exactly one cell must be specified")

        cell = cells[0]

        if not isinstance(cell, dict):
            raise ValueError("Invalid cell configuration")

        required = {"plmn", "nci", "ssb_block_power_dbm"}

        if set(cell) != required:
            raise ValueError("Unexpected cell configuration fields")

        plmn = cell["plmn"]
        nci = cell["nci"]
        power = cell["ssb_block_power_dbm"]

        if (
            plmn != "00101"
            or type(nci) is not int
            or nci != 6733824
        ):
            raise PermissionError(
                "Cell is outside the testbed allowlist"
            )

        if type(power) is not int or not -60 <= power <= 50:
            raise ValueError(
                "SSB power must be an integer between -60 and 50 dBm"
            )

        return json.dumps(payload)

    def _prepare_ocudu_rrm_command(self, payload):
        """Validate a slice RRM policy before execution."""

        if not isinstance(payload, dict):
            raise ValueError("Invalid RRM command payload")

        if set(payload) != {"cmd", "policies"}:
            raise ValueError("Unexpected RRM command fields")

        if payload["cmd"] != "rrm_policy_ratio_set":
            raise ValueError("Unsupported OCUDU command")

        policies = payload["policies"]

        if not isinstance(policies, dict):
            raise ValueError("Invalid RRM policies")

        required = {
            "resourceType",
            "rRMPolicyMemberList",
            "min_prb_policy_ratio",
            "max_prb_policy_ratio",
            "dedicated_ratio",
        }

        if set(policies) != required:
            raise ValueError("Unexpected RRM policy fields")

        if policies["resourceType"] != "PRB":
            raise ValueError("Unsupported RRM resource type")

        members = policies["rRMPolicyMemberList"]

        if not isinstance(members, list) or len(members) != 1:
            raise ValueError("Exactly one slice must be specified")

        member = members[0]

        if not isinstance(member, dict):
            raise ValueError("Invalid slice member")

        if set(member) != {"plmn", "sst"}:
            raise PermissionError(
                "Only the configured slice without SD is permitted"
            )

        if (
            member["plmn"] != "00101"
            or type(member["sst"]) is not int
            or member["sst"] != 1
        ):
            raise PermissionError(
                "Slice is outside the testbed allowlist"
            )

        minimum = policies["min_prb_policy_ratio"]
        maximum = policies["max_prb_policy_ratio"]
        dedicated = policies["dedicated_ratio"]

        if type(minimum) is not int or not 0 <= minimum <= 100:
            raise ValueError("Invalid minimum PRB ratio")

        if type(maximum) is not int or not 1 <= maximum <= 100:
            raise ValueError("Invalid maximum PRB ratio")

        if minimum > maximum:
            raise ValueError("Minimum PRB ratio cannot exceed maximum")

        if type(dedicated) is not int or dedicated != 0:
            raise ValueError("Dedicated PRB ratio must be zero")

        return json.dumps(payload)

    def handle_command(self, payload):
        """Dispatch configuration commands received through AI-NNC."""

        if not isinstance(payload, dict):
            print("[srsRAN] Invalid command payload", flush=True)
            return False

        name = payload.get("cmd")

        if name in (
            "ue_prb_limits_set",
            "ue_mcs_limits_set",
            "rrm_policy_ratio_set",
            "ssb_set",
            "ue_pusch_power_control_set",
        ):
            try:
                response = self._send_ocudu_configuration_command(payload)

            except PermissionError as error:
                print(f"[srsRAN] Execution blocked: {error}", flush=True)
                return False

            except RuntimeError as error:
                print(f"[srsRAN] Command rejected: {error}", flush=True)
                return False

            except (
                ValueError,
                OSError,
                websocket.WebSocketException,
            ) as error:
                print(
                    f"[srsRAN] Configuration error: {error}. "
                    "Verify network state before retrying.",
                    flush=True,
                )
                return False

            print(
                f"[srsRAN] OCUDU acknowledged {name}: "
                f"payload={json.dumps(payload, sort_keys=True)} "
                f"timestamp={response['timestamp']}",
                flush=True,
            )

            return True

        print("[srsRAN] Unsupported command", flush=True)
        return False


if __name__ == "__main__":
    NodeRunner().run()
