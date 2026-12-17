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

## Current Progress

OCUDU and AI-NNC running together on VPS.

Fixed issues with timestamps and retrieving measurements. All 32 measurement and freshness unit tests passing.

Tested retrieving measurements through MCP, previously only 4/12 requests returned fresh measurements, now 12/12 after changing the buffering.

Successfully retrieved and stored 2 fresh observations using LangGraph, both contained the same measurements as the requests were only 2 seconds apart.

Configuration application successfully running on the VPS alongside the measurement application.

Tested issuing PRB configurations through MCP. Invalid configuration rejected by the command validator, valid configuration successfully sent through the message broker and received by the srsRAN node adapter. Actual execution on OCUDU still disabled.

## Current Issues

Still getting real-time failures, need to investigate further and see how much of an impact this will have on experiments.

Some measurements unavailable or contain simulated placeholder values.

Need to enable and test actual configuration changes on OCUDU and implement rollback.

Encountered an issue where the srsRAN node was no longer registered despite still running and sending alive messages. Restarting the node resolved this, need to investigate why this happened.