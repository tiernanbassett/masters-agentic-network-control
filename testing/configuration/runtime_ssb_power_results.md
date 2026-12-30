# Runtime SSB Power Testing - 30/12/2026

OCUDU already supports changing SSB power through the websocket but was getting timeouts whenever the power was changed. Modified the test mode F1AP adapter to acknowledge gNB-DU configuration updates.

Tested with the delay7 slicing configuration and 1 simulated UE.

| Test | SSB Power (dBm) | Response Time (ms) |
|---|---:|---:|
| Original | -16 | - |
| Reduce | -20 | 31 |
| Increase | -12 | 28 |
| Restore | -16 | 6 |

Seems to work as expected. Checked the DU logs and all 3 configuration changes completed successfully.

Restored SSB power to -16 dBm. UE continued transmitting and receiving traffic and the websocket remained responsive throughout.

Using a dummy radio so can't verify whether changing SSB power actually affects signal strength or coverage.

Also tested 10 invalid inputs, all rejected before transmission.

All done directly through the websocket, still need to integrate with AI-NNC.
