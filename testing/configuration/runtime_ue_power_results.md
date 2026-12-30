# Runtime UE Power Control Testing - 30/12/2026

Modified OCUDU to allow changing the target PUSCH SINR for individual UEs through the websocket without restarting the gNB. Also added the configured target SINR to the existing UE measurements sent to InfluxDB.

Tested with the delay7 slicing configuration and 1 simulated UE. Took 5 measurements for each configuration.

| Test | Target SINR (dB) | Response Time (ms) | Avg DL Mbps | Avg UL Mbps |
|---|---:|---:|---:|---:|
| Original | 10 | - | 55.36 | 23.95 |
| Increase | 15 | 18 | 56.54 | 24.44 |
| Reduce | 5 | 22 | 55.67 | 24.08 |
| Fractional | 12.5 | 20 | 54.82 | 23.73 |
| Restore | 10 | 19 | 56.24 | 24.42 |

All configuration changes appeared correctly in InfluxDB. Also checked that changing the target SINR didn't affect the existing PRB and MCS limits.

Restored the original target of 10dB. Checked the container afterwards, no restarts.

Throughput stayed roughly the same throughout. Closed-loop power control was disabled and the simulated UE has a hardcoded uplink SINR of 100dB so couldn't verify the effect on actual UE transmit power.

Also tested the existing PUSCH power controller using synthetic power headroom reports and a simulated SINR of 10dB.

| Target SINR (dB) | TPC Command | Power Adjustment (dB) |
|---|---:|---:|
| 20 | 3 | +3 |
| 5 | 0 | -1 |
| 10 | 1 | 0 |

Changing the target SINR resulted in the expected transmit power control commands.

Added 12 remote command tests and 5 scheduler tests. All 92 remote command tests and 186 scheduler tests passed.

18 offline Python checks passed.

All runtime testing done directly through the websocket, still need to integrate with AI-NNC.