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

## Runtime RRM Policy Testing

Added runtime_rrm_policy.py to send commands directly to OCUDU through the websocket and collect_rrm_measurements.py to retrieve measurements from InfluxDB and save to CSV.

Modified OCUDU to support network slicing with the simulated UE. Tested changing minimum and maximum PRB allocation ratios for a network slice without restarting the gNB.

## Runtime SSB Power Testing

Added runtime_ssb_power.py to send commands directly to OCUDU through the websocket.

Modified the test mode F1AP adapter to acknowledge gNB-DU configuration updates. Tested reducing, increasing and restoring SSB power without restarting the gNB.

Using a dummy radio so can't verify the effect on signal strength or coverage.

10 offline Python checks passed.

Results in runtime_ssb_power_results.md.

## Runtime UE Power Control Testing

Added runtime_ue_power_control.py to send commands directly to OCUDU through the websocket and collect_ue_power_measurements.py to retrieve measurements from InfluxDB and save to CSV.

Tested increasing, reducing and restoring the target PUSCH SINR without restarting the gNB. Also tested a fractional value and checked that PRB and MCS limits remained unchanged.

18 offline Python checks passed.

Results in runtime_ue_power_results.md.

## OCUDU Unit Tests

Added 10 C++ tests for PRB configuration and another 14 when implementing MCS configuration.

Built du_high_remote_commands_test in a separate Docker container with BUILD_TESTING enabled. All 80 tests passed including the existing tests.

Added another 12 remote command tests and 5 scheduler tests when implementing UE power control.

Built and ran du_high_remote_commands_test and sched_ue_context_test. All 92 remote command tests and 186 scheduler tests passed.
