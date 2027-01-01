# MCP Configuration Testing - 01/01/2027

Integrated all 5 configuration commands with AI-NNC.

Tested with the delay7 slicing configuration and 1 simulated UE. Took 5 measurements per stage.

## PRB Limits

Changed max DL PRBs from 275 to 25 and back to 275.

| Test | Avg DL PRBs | DL Mbps | UL Mbps |
|---|---:|---:|---:|
| Original | 49.54 | 57.27 | 24.71 |
| Restricted | 25.00 | 30.12 | 25.26 |
| Restored | 49.54 | 58.16 | 25.10 |

DL throughput dropped by roughly 47% and recovered after restoring the original limit.

## MCS Limits

Changed max DL MCS from 28 to 18 and back to 28.

| Test | Avg DL MCS | DL Mbps | UL Mbps |
|---|---:|---:|---:|
| Original | 27 | 57.07 | 24.62 |
| Restricted | 18 | 37.50 | 24.78 |
| Restored | 27 | 56.21 | 24.25 |

DL throughput dropped by roughly 34%. PRB usage stayed roughly the same.

## RRM Policy

Changed the max PRB ratio for the slice from 100% to 50% and back to 100%.

| Test | Avg DL PRBs | Avg UL PRBs | DL Mbps | UL Mbps |
|---|---:|---:|---:|---:|
| Original | 49.57 | 39.67 | 58.18 | 25.11 |
| Restricted | 25.00 | 23.33 | 30.09 | 14.72 |
| Restored | 49.54 | 39.67 | 58.15 | 25.09 |

Affected both DL and UL throughput. Individual UE PRB and MCS limits stayed the same.

Checked websocket acknowledgements and scheduling behaviour. Don't have the current slice ratios in InfluxDB yet.

## SSB Power

Changed SSB power from -16 to -20, -12 and back to -16 dBm.

All commands acknowledged and websocket remained responsive. UE continued transmitting and receiving traffic.

Can't verify the effect on signal strength or coverage with the dummy radio.

## UE Power Control

Changed target PUSCH SINR from 10 to 15, 5, 12.5 and back to 10 dB.

All 25 measurements contained the expected target SINR. PRB and MCS limits stayed the same.

Closed-loop power control disabled in the simulation so couldn't verify actual UE transmit power changes.

## Other

90 UE measurements collected across the 5 automated experiments. No gNB restarts and none of the experiments needed the direct websocket recovery fallback.

Also tested invalid inputs, execution switches and restricting commands to the configured UE, cell and slice.

Still getting some real-time processing warnings on the VPS.
