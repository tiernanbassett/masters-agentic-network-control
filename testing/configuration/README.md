# Configuration Testing

Command flow:
MCP -> Configuration app -> Command validator -> Message broker -> srsRAN node adapter

21 unit tests for command validation, serialisation and submission using mocked transmission.

Tested issuing valid and invalid PRB configurations through MCP. Invalid configuration rejected by validator, valid configuration received by node adapter. Actual execution through AI-NNC still disabled.

## Runtime PRB Testing

Added runtime_ue_prb_limits.py to send commands directly to OCUDU through the websocket and collect_prb_measurements.py to retrieve measurements from InfluxDB and save to CSV.

Tested changing DL and UL PRB limits independently and restoring both without restarting the gNB. Also tested 7 invalid commands and an unknown RNTI, all rejected.

13 offline Python checks passed.

Results in runtime_prb_results.md.

## Runtime MCS Testing

Added runtime_ue_mcs_limits.py to send commands directly to OCUDU through the websocket and collect_mcs_measurements.py to retrieve measurements from InfluxDB and save to CSV.

Tested changing DL and UL MCS limits independently and restoring both without restarting the gNB. Also tested 12 invalid commands and an unknown RNTI, all rejected.

Tested changing PRB and MCS limits together to make sure changing one doesn't overwrite the other. Both can be changed and restored independently.

11 offline Python checks passed.

Results in runtime_mcs_results.md.

## OCUDU Unit Tests

Added 10 C++ tests for PRB configuration and another 14 when implementing MCS configuration.

Built du_high_remote_commands_test in a separate Docker container with BUILD_TESTING enabled. All 80 tests passed including the existing tests.