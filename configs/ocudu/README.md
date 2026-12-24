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

Currently using gnb_simulated_dev_ue_delay7.yml, 20MHz bandwidth, time scaling of 10, max_proc_delay of 7 and 1 simulated UE.

Was getting a lot of real-time failures, possibly due to shared CPUs on the VPS. Tried increasing max_proc_delay from the default of 5 to 7 to give more time for processing. Seems to have helped, approximately 43% less real-time failure warnings on average across 2 tests compared to the original test. Need to do more testing to see how consistent this is.

Tested changing max_rb_size in pdsch to see if limiting the number of PRBs would affect the simulated UE. Tested with the original configuration, 25 PRBs, 10 PRBs and then back to the original configuration. Took 12 measurements over 2 minutes for each.

Average downlink throughput went from 55.04Mbps to 28.78Mbps and 11.28Mbps respectively, then back to 55.86Mbps after restoring the original configuration. Uplink throughput stayed roughly the same throughout.

Also tested changing max_ue_mcs in pdsch with the original configuration, MCS 18, MCS 10 and then back to the original configuration. Used the previous recovery test as the baseline.

Average downlink throughput went from 55.86Mbps to 35.88Mbps and 19.87Mbps respectively, then back to 55.91Mbps after restoring the original configuration. Uplink throughput stayed roughly the same throughout.

Was expecting BLER to decrease with lower MCS but results were inconsistent, possibly affected by the real-time failures on the VPS. Need to investigate further.

Both PRB and MCS limits seem suitable for exposing to the agent. Can now change PRB limits dynamically, still need to look into MCS.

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

Verified that applying both patches to the original OCUDU commit reproduces the modified source code.

## Current Progress

OCUDU and AI-NNC running together on VPS.

Fixed issues with timestamps and retrieving measurements. All 32 measurement and freshness unit tests passing.

Tested retrieving measurements through MCP, previously only 4/12 requests returned fresh measurements, now 12/12 after changing the buffering.

Successfully retrieved and stored 2 fresh observations using LangGraph, both contained the same measurements as the requests were only 2 seconds apart.

Configuration application successfully running on the VPS alongside the measurement application.

Tested issuing PRB configurations through MCP. Invalid configuration rejected by the command validator, valid configuration successfully sent through the message broker and received by the srsRAN node adapter. Actual execution through AI-NNC still disabled.

Modified the OCUDU C++ source code to include max_dl_prbs and max_ul_prbs in the measurements sent to InfluxDB. Rebuilt the gNB docker image.

Tested retrieving the new fields from InfluxDB, 275 across 5 consecutive measurements. This is the default unrestricted UE limit, the cell itself only has 51 PRBs.

Added ue_prb_limits_set websocket command to OCUDU. Tested changing DL and UL PRB limits independently and restoring both without restarting the gNB. Measurements updated correctly in InfluxDB.

Changing the DL limit to 25 roughly halved throughput and restoring it to 275 brought throughput back up. Also tested invalid commands and an unknown RNTI, all rejected.

Results in testing/configuration/runtime_prb_results.md.

Saved the working docker image as ocudu/gnb:runtime-prb.

## Current Issues

Still getting real-time failures, need to investigate further and see how much of an impact this will have on experiments.

Some measurements unavailable or contain simulated placeholder values.

Need to integrate the new PRB command with AI-NNC and implement rollback.

Need to look into changing MCS limits dynamically as well.

Encountered an issue where the srsRAN node was no longer registered despite still running and sending alive messages. Restarting the node resolved this, need to investigate why this happened.

Had the same issue again with the srsRAN node losing registration despite still sending alive messages. Also noticed the node ignores the response to alive messages so doesn't attempt to register again.