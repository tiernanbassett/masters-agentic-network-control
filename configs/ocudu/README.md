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

Currently using 20MHz bandwidth with a time scaling factor of 10, however further testing is needed.

## InfluxDB

Changed from in-memory storage to file-based storage. Need to verify that measurements are retained following a restart.

## Patches and Overrides

- `local-changes.patch`: InfluxDB modification and symbolic link workaround for Windows.
- `linux-changes.patch`: Only includes the InfluxDB modification.
- `docker-compose.vps.yml`: Restricts exposed ports to localhost.

## Current Progress

- OCUDU and AI-NNC successfully running on the VPS.
- Fixed measurement polling and timestamp issues.
- All 32 measurement retrieval and freshness unit tests pass.
- Additional UE measurements and freshness assessment successfully tested end-to-end using LangGraph.
- Two fresh observations stored, however both contained the same source measurements.

## Current Issues

- Still encountering real-time scheduling issues in OCUDU.
- Measurements appear to become available in batches. Of 12 requests, 4 returned fresh measurements, 1 returned stale measurements and 7 returned no data.
- Need to verify InfluxDB persistence.
- Some measurements are unavailable or contain simulated placeholder values.
- Need to test the configuration application on the VPS.