# Integration sample project

## Run the integrations

From the repository root with Python 3.11 or later activated, install the optional ACP support and run:

```sh
python -m pip install "olyder[acp]"
python examples/integrations/verify_sdk.py
python examples/integrations/verify_mcp.py
python examples/integrations/verify_acp.py
```

Each example verifies the same file-only contract and exits with `0` for passed verification. The SDK writes a standard report. The MCP example uses a local JSON-RPC stdio client. The ACP example uses the protocol SDK as a fake editor. They require no inference, API keys, network requests, or command-check grants. The ACP package is needed only for the ACP example.

## Verify on GitHub Actions

The repository CI calls the published-package reusable workflow with this sample?s spec. To try the same pattern in your repository, place this README and `olyder.json` in a sample project and follow the [workflow guide](../../docs/GITHUB_ACTIONS.md#call-the-reusable-workflow). Change `spec-path` to the file you copied. A spec at repository root can use the default.
