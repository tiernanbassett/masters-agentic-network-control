# OCUDU Configuration

This directory contains the different OCUDU configurations and modifications made during development.

## OCUDU Version

Commit used: `f1cbdf65130f1143feed0b8ea225894184f0b294`

## gNB Configurations

Different configurations for testing OCUDU with and without a simulated UE, as well as different bandwidths and time scaling factors.

20MHz bandwidth with a time scaling factor of 5 has worked best so far, however there are still stability issues.

## InfluxDB

Changed from in-memory storage to file-based storage as measurements were being lost when WSL crashed. Need to verify that measurements are retained following a restart.

## Patches

- `local-changes.patch`: Local modifications made to OCUDU, including a workaround for a symbolic link issue on Windows.
- `linux-changes.patch`: Only includes the InfluxDB modification, as the symbolic link workaround should not be needed on native Linux.

## Current Issues

Running the full setup on my laptop has caused WSL to crash multiple times, likely due to computational resource limitations.

Could run the experimental setup on a cloud server or make use of computing resources from Trinity. Need to investigate this.

Live measurements have successfully been retrieved from OCUDU using AI-NNC and LangGraph, however the additional UE measurements and freshness assessment still need to be tested end-to-end. All 28 unit tests for these pass.