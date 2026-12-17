# Configuration Testing

Command flow:
MCP -> Configuration app -> Command validator -> Message broker -> srsRAN node adapter

21 unit tests for command validation, serialisation and submission using mocked transmission.

Tested issuing valid and invalid PRB configurations through MCP. Invalid configuration rejected by validator, valid configuration received by node adapter. Actual execution on OCUDU still disabled.