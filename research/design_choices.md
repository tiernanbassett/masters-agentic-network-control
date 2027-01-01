# Design Choices

This file includes some reasoning around design choices

## AI-NNC

Using AI-NNC: Modular, open source, flexible, supports MCP

Alternatives: ORAN-RIC - no built-in MCP support, requires more work to add agent

In the AI-NNC there is an srsRAN node but it only sends measurements, could come up with some way to issue commands using handle_command()?

## Controller Comparison
Found example RICs for OCUDU, flexRIC and ORAN SC RIC. Unsure on how to adapt AI-NNC to issue commands to OCUDU, needs more research. Possible API?, FlexRIC and ORAN SC RIC could be used as a bridge? But dont know about the added complexity.

LangGraph chosen

## OCUDU

OCUDU to issue commands: Open source, supports changin resource block allocation policies over a wireless network

Alternatives: TBD

Potential parameters: tx power, resource block allocation, scheduling

OCUDU chosen

## Evaluation

Evaluation: Could compare agent to optimisation algorithms, baselines etc.

## Agent Harness
OpenClaw(existing environment, schedulers)
Hermes(existing environment, schedulers)
OpenCode(existing environment) 
LangGraph(persistent states, straightforward workflow that must be followed)
OpenAI SDK (session saving, built in loop)

LangGraph more programmable but more work required then. Others dont have as explicit a flow and may require more work to implement the exact loop i want.
So depends if I want to program more of an environment or more of a structure, not sure which is better and which is more work.

LangGraph chosen

## Connecting OCUDU to AI-NNC
Need to bridge gap, will likely extend srsRAN node adapter to handle wireless configs (PRB allocation, tx power, not sure yet).

Can maybe connect to seperate xApp to route to sepserate RIC (ORAN SC RIC, FlexRIC both mentioned in OCUDU docs, ORAN SC RIC repo has a simple_rc_xapp file that can issue configs for prb allocations, need to do deeper research into available xapps and test how it works with OCUDU)

Might help with resolving issue of configuring E2 interface myself and support modularity

Potentially Sending Configs: Agent -> AI-NNC app -> message broker -> Node adapter -> xApp -> RIC -> OCUDU
Receiving measurments: Example wireless node uses influxDB, dont know how this can relate to a wireless sim on OCUDU, need to research thia

Alternative to that:
Make use of websocket + json, flow: agent sends configs to app, app commands have their own mcp and validation, commands sent to controller who sends it to the message broker, then subscribed nodes with ocudu websocket interface configure their parameters that way

## Pre-action safety
In the app there is a command_validator in AI-NNC, this can act as a guardrail in my loop

## Post-action safety
Checkpoint before add_command is called to save the current configuration. Agent then observes the next measurements and decides if a rollback is needed. Rollback itself handled by a separate app.

Need to make sure measurements are actually from after the configuration change and consider other factors that could affect performance (increased network traffic etc.)

## Agent Action Space
Looked further into the OCUDU source code, can already change PRB limits for individual UEs but existing RIC implementation applies the same limits to both uplink and downlink.

Modified OCUDU to include max_dl_prbs and max_ul_prbs in the existing measurements sent to InfluxDB instead of adding another websocket command to retrieve configurations.

Added ue_prb_limits_set websocket command to allow changing DL and UL PRB limits independently. Tested changing and restoring both without restarting the gNB. Seems to work well, limiting DL to 25 PRBs roughly halved throughput.

Looked into how OCUDU handles MCS selection and link adaptation. Decided to modify the maximum allowed MCS rather than directly setting the MCS so the existing link adaptation can still operate within the configured limits.

Added ue_mcs_limits_set websocket command to allow changing DL and UL MCS limits independently for individual UEs. Also added max_dl_mcs and max_ul_mcs to the existing measurements sent to InfluxDB.

Tested changing and restoring both without restarting the gNB. Limiting DL MCS to 18 reduced DL throughput by roughly 35% and limiting UL MCS to 15 reduced UL throughput by roughly 48%.

Decided to keep PRB and MCS commands separate so they can be validated independently. Tested changing both together to make sure changing one doesn't overwrite the other.

Can now independently change 4 parameters for each UE (max DL PRBs, max UL PRBs, max DL MCS and max UL MCS).

Could use these to test how the agent responds to performance degradation caused by its own configuration changes, whether it can identify which change caused the degradation and whether it can restore the previous configuration.

Added RRM policy configuration so the agent can change minimum and maximum PRB allocation ratios for individual network slices.

Also tested changing SSB power at cell level. Had to modify the test mode F1AP adapter to get this working with the simulated UE.

Can verify that the configuration changes are processed but can't verify the effect on signal strength or coverage using a dummy radio. Could still use this to test the agent's guardrails and rollback functionality.

Decided to expose the target PUSCH SINR to the agent so OCUDU's existing closed-loop power controller can calculate the appropriate transmit power adjustments.

Added ue_pusch_power_control_set websocket command and included the configured target SINR in the existing UE measurements.

The simulated UE has a hardcoded uplink SINR of 100dB so can't properly test the effect on actual transmit power. Tested the scheduler separately using synthetic power headroom reports and a simulated SINR of 10dB. Changing the target resulted in the expected transmit power control commands.

Can use this to test configuration validation and rollback. PRB and MCS limits are more suitable for experiments involving measurable throughput degradation and recovery.

Thinking of having one get_network_summary() tool which returns all measurements + current configuration. Agent can then decide what commands to issue, if a rollback is needed or if no action is needed. Command validators in the apps act as pre-action guardrails.

## Agent memory
Past actions + associated results, past measurements, past parameters (could possibly combine measurmeents and parameters into one tool call), could use timestamps for actions and the following measurements. Need to know the current measurements + configuration, as well as the last one (checkpoint) in case of rollback.

For memory: SQLite, Postgres, MongoDB, Redis, HydraDB

## Configuration Application

Integrated all 5 commands with AI-NNC. Decided to use the existing message broker and send websocket commands from the wireless node adapter.

Added separate execution switches for each command so I can test them independently. All disabled by default.

Also added validation at the node to restrict execution to the configured UE, cell and slice.

Noticed MCP can return success even when a command is rejected. Need to check the actual command status. Also sent doesn't necessarily mean executed so need to verify the result using measurements.

PRB, MCS and RRM all seem useful for testing degradation and rollback. Restricting DL PRBs and MCS mainly affected DL throughput whereas restricting the slice affected both DL and UL.

Need to look at retrieving the current RRM and SSB configuration for checkpointing and rollback.
