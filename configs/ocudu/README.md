# OCUDU Configuration

This directory contains the different OCUDU configurations and modifications made during development.

## OCUDU Version

Commit used: `f1cbdf65130f1143feed0b8ea225894184f0b294`

## Experimental Setup

Moved the setup to a cloud VPS due to repeated WSL crashes.

- Contabo Cloud VPS 8
- Ubuntu 24.04 LTS
- 8 shared vCPUs
- 24GB RAM
- 150GB NVMe storage

Accessed using SSH and VS Code Remote SSH. No memory issues encountered so far.

## gNB Configurations

Different configurations for testing OCUDU with and without a simulated UE, as well as different bandwidths and time scaling factors.

Currently using gnb_simulated_dev_ue_delay7_slicing.yml, 20MHz bandwidth, time scaling of 10, max_proc_delay of 7 and 1 simulated UE.

Was getting a lot of real-time failures, possibly due to shared CPUs on the VPS. Tried increasing max_proc_delay from the default of 5 to 7 to give more time for processing. Seems to have helped, approximately 43% less real-time failure warnings on average across 2 tests compared to the original test. Need to do more testing to see how consistent this is.

Tested changing max_rb_size in pdsch to see if limiting the number of PRBs would affect the simulated UE. Tested with the original configuration, 25 PRBs, 10 PRBs and then back to the original configuration. Took 12 measurements over 2 minutes for each.

Average downlink throughput went from 55.04Mbps to 28.78Mbps and 11.28Mbps respectively, then back to 55.86Mbps after restoring the original configuration. Uplink throughput stayed roughly the same throughout.

Also tested changing max_ue_mcs in pdsch with the original configuration, MCS 18, MCS 10 and then back to the original configuration. Used the previous recovery test as the baseline.

Average downlink throughput went from 55.86Mbps to 35.88Mbps and 19.87Mbps respectively, then back to 55.91Mbps after restoring the original configuration. Uplink throughput stayed roughly the same throughout.

Was expecting BLER to decrease with lower MCS but results were inconsistent, possibly affected by the real-time failures on the VPS. Need to investigate further.

Both PRB and MCS limits seem suitable for exposing to the agent. Can now change both dynamically without restarting the gNB.

## InfluxDB

Changed from in-memory storage to file-based storage due to WSL crashes. Tested restarting the container and the measurements were still there afterwards.

## Telegraf

Was having issues with measurements only becoming available every 30-40 seconds despite measurements being generated roughly every 10 seconds.

Likely due to python buffering the output of ws_adapter.py. Added PYTHONUNBUFFERED=1 to the Telegraf container which seems to have fixed this.

Average measurement age went from 27.08s to 5.61s across 24 requests before and after the change.

## Patches and Overrides

- local-changes.patch: InfluxDB modification and symbolic link workaround for Windows.
- linux-changes.patch: Only includes the InfluxDB modification.
- docker-compose.vps.yml: Restricts exposed ports to localhost and disables python output buffering in Telegraf.
- patches/0001-ue-prb-telemetry.patch: Modified OCUDU to include the configured uplink and downlink PRB limits in the existing UE measurements. Also fixed a potential issue when looking up an unknown RNTI.
- patches/0002-runtime-ue-prb-control.patch: Modified OCUDU to allow changing DL and UL PRB limits independently through the websocket. Apply after 0001.
- patches/0003-runtime-ue-mcs-control.patch: Modified OCUDU to allow changing DL and UL MCS limits independently through the websocket. Also added the configured MCS limits to the existing UE measurements. Apply after 0002.
- patches/0004-test-ue-slice-support.patch: Modified OCUDU to support network slicing with the simulated UE. Apply after 0003.
- patches/0005-test-ue-ssb-power-support.patch: Modified the test mode F1AP adapter to acknowledge gNB-DU configuration updates. Apply after 0004.
- patches/0006-runtime-ue-pusch-power-control.patch: Modified OCUDU to allow changing the target PUSCH SINR for individual UEs through the websocket. Also added the configured target SINR to the existing UE measurements. Apply after 0005.

Verified that applying all 6 patches in order to the original OCUDU commit reproduces the modified source and test files.

Git tree hash: d740f41e4902345b4dfabc5a222649d5319e9ac9

## Current Progress

OCUDU and AI-NNC running together on VPS.

Fixed issues with timestamps and retrieving measurements. All 32 measurement and freshness unit tests passing.

Tested retrieving measurements through MCP, previously only 4/12 requests returned fresh measurements, now 12/12 after changing the buffering.

Successfully retrieved and stored 2 fresh observations using LangGraph, both contained the same measurements as the requests were only 2 seconds apart.

Configuration application successfully running on the VPS alongside the measurement application.

Tested issuing PRB configurations through MCP. Invalid configuration rejected by the command validator, valid configuration successfully sent through the message broker and received by the srsRAN node adapter. Execution now supported through the wireless node adapter.

Modified the OCUDU C++ source code to include max_dl_prbs and max_ul_prbs in the measurements sent to InfluxDB. Rebuilt the gNB docker image.

Tested retrieving the new fields from InfluxDB, 275 across 5 consecutive measurements. This is the default unrestricted UE limit, the cell itself only has 51 PRBs.

Added ue_prb_limits_set websocket command to OCUDU. Tested changing DL and UL PRB limits independently and restoring both without restarting the gNB. Measurements updated correctly in InfluxDB.

Changing the DL limit to 25 roughly halved throughput and restoring it to 275 brought throughput back up. Also tested invalid commands and an unknown RNTI, all rejected.

Results in testing/configuration/runtime_prb_results.md.

Saved the working docker image as ocudu/gnb:runtime-prb.

Added ue_mcs_limits_set websocket command to OCUDU. Also added max_dl_mcs and max_ul_mcs to the measurements sent to InfluxDB.

Tested changing DL and UL MCS limits independently and restoring both without restarting the gNB. Restricting DL MCS to 18 reduced DL throughput by roughly 35% and restricting UL MCS to 15 reduced UL throughput by roughly 48%.

Also tested changing PRB and MCS limits together to make sure changing one doesn't overwrite the other. Both can be changed and restored independently.

Results in testing/configuration/runtime_mcs_results.md.

Saved the working docker image as ocudu/gnb:runtime-mcs.

Built and ran du_high_remote_commands_test in a separate docker container. All 80 tests passed including the new PRB and MCS tests.

Modified OCUDU to support network slicing with the simulated UE. Tested changing RRM policy ratios through the websocket without restarting the gNB.

OCUDU already supports changing SSB power but was getting timeouts whenever the power was changed. Modified the test mode F1AP adapter to acknowledge gNB-DU configuration updates which seems to have fixed this.

Tested reducing, increasing and restoring SSB power without restarting the gNB. Using a dummy radio so can't verify the effect on signal strength or coverage.

Results in testing/configuration/runtime_ssb_power_results.md.

Saved the working docker image as ocudu/gnb:runtime-ssb.

Added ue_pusch_power_control_set websocket command to OCUDU. Also added target_pusch_sinr_db to the measurements sent to InfluxDB.

Tested changing the target PUSCH SINR from 10dB to 15dB, 5dB, 12.5dB and back to 10dB without restarting the gNB. All configuration changes appeared correctly in InfluxDB and didn't affect the existing PRB and MCS limits.

The simulated UE has a hardcoded uplink SINR of 100dB and doesn't provide power headroom reports through the existing test traffic so couldn't verify the effect on actual UE transmit power.

Added 5 scheduler tests including one to verify that changing the target SINR results in the expected transmit power control commands.

All 92 remote command tests and 186 scheduler tests passed.

Results in testing/configuration/runtime_ue_power_results.md.

Saved the working docker image as ocudu/gnb:runtime-ue-power.

Integrated PRB, MCS, RRM policy, SSB power and UE power control with AI-NNC.

Tested all 5 through MCP without restarting the gNB. Added docker-compose.controls.yml to enable and disable individual commands.

Results in testing/configuration/mcp_configuration_results.md.

## Current Issues

Still getting real-time failures, need to investigate further and see how much of an impact this will have on experiments.

Some measurements unavailable or contain simulated placeholder values.

Still need to implement rollback.

Unable to verify actual RF power changes using the dummy radio and simulated UE.

Encountered an issue where the srsRAN node was no longer registered despite still running and sending alive messages. Restarting the node resolved this, need to investigate why this happened.

Had the same issue again with the srsRAN node losing registration despite still sending alive messages. Also noticed the node ignores the response to alive messages so doesn't attempt to register again.
