# Configuration Testing

Command flow:
MCP -> Configuration app -> Command validator -> Message broker -> srsRAN node adapter

21 unit tests for command validation, serialisation and submission using mocked transmission.

Tested issuing valid and invalid PRB configurations through MCP. Invalid configuration rejected by validator, valid configuration received by node adapter. Actual execution through AI-NNC still disabled.

## Runtime PRB Testing

Added runtime_ue_prb_limits.py to send commands directly to OCUDU through the websocket and collect_prb_measurements.py to retrieve measurements from InfluxDB and save to CSV.

Tested changing DL and UL PRB limits independently and restoring both without restarting the gNB. Also tested 7 invalid commands and an unknown RNTI, all rejected.

13 offline Python checks passed. Added 10 C++ unit tests to OCUDU, still need to run these.

Results in runtime_prb_results.md.