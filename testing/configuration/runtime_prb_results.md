# Runtime PRB Testing - 24/12/2026

Modified OCUDU to allow changing the max DL and UL PRBs for individual UEs independently through the websocket without restarting the gNB.

Tested with the usual delay7 configuration and 1 simulated UE. Took 5 measurements for each configuration.

| Test | Max DL PRBs | Max UL PRBs | Avg DL PRBs Used | Avg UL PRBs Used | DL Mbps | UL Mbps |
|---|---:|---:|---:|---:|---:|---:|
| Original | 275 | 275 | 49.26 | 39.60 | 54.53 | 23.67 |
| Restrict DL | 25 | 275 | 25.00 | 39.67 | 28.82 | 24.27 |
| Restrict UL | 25 | 40 | 25.00 | 37.00 | 28.80 | 22.69 |
| Restore DL | 275 | 40 | 49.57 | 37.00 | 57.27 | 23.23 |
| Restore UL | 275 | 275 | 49.54 | 39.67 | 56.91 | 24.54 |

Seems to work as expected. Changing the DL limit to 25 roughly halved throughput. Changing the UL limit afterwards didn't affect the DL limit and vice versa.

Restored both to 275 and throughput recovered. Checked the container before and after, no restarts.

Also tested 7 invalid commands and an unknown RNTI, all rejected.

All done directly through the websocket, still need to integrate with AI-NNC.