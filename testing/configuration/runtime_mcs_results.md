# Runtime MCS Testing - 26/12/2026

Modified OCUDU to allow changing the max DL and UL MCS for individual UEs independently through the websocket without restarting the gNB.

Tested with the usual delay7 configuration and 1 simulated UE. Took 5 measurements for each configuration.

| Test | Max DL MCS | Max UL MCS | Avg DL MCS | Avg UL MCS | DL Mbps | UL Mbps |
|---|---:|---:|---:|---:|---:|---:|
| Original | 28 | 28 | 27 | 27 | 56.93 | 24.57 |
| Restrict DL | 18 | 28 | 18 | 27 | 36.92 | 24.45 |
| Restrict UL | 18 | 15 | 18 | 15 | 36.89 | 12.75 |
| Restore DL | 28 | 15 | 27 | 15 | 56.02 | 12.62 |
| Restore UL | 28 | 28 | 27 | 27 | 55.42 | 23.95 |

Seems to work as expected. Changing the DL limit to 18 reduced throughput by roughly 35% and changing the UL limit to 15 reduced UL throughput by roughly 48%.

Restored both to 28 and throughput recovered.

Also tested changing PRB and MCS limits together to make sure changing one doesn't overwrite the other.

| Test | Max DL PRBs | Max DL MCS | Avg DL PRBs Used | DL Mbps | UL Mbps |
|---|---:|---:|---:|---:|---:|
| Original | 275 | 28 | 49.29 | 55.42 | 23.95 |
| Restrict PRBs | 25 | 28 | 24.97 | 27.69 | 23.36 |
| Restrict MCS | 25 | 18 | 25.00 | 18.72 | 24.36 |
| Restore PRBs | 275 | 18 | 49.43 | 36.59 | 24.21 |
| Restore MCS | 275 | 28 | 49.12 | 51.76 | 22.34 |

Changing MCS didn't affect the PRB limit and vice versa. Throughput slightly lower after restoring both but all configuration parameters restored correctly.

Checked the container before and after, no restarts.

Also tested 12 invalid commands and an unknown RNTI, all rejected.

All done directly through the websocket, still need to integrate with AI-NNC.