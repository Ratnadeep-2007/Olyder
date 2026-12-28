# Public Python API

Use the SDK in a Python environment that has Olyder installed.

```python
from olyder.sdk import Permissions, run

result = run("olyder.json", permissions=Permissions())
print(result["status"], result["paths"])
```

A default run permits file checks. Review a contract before granting `Permissions(allow_exec=True)`. Networked evidence requires `allow_network=True`. An executing builder requires `execute_builder=True` and an isolated backend or explicit authorization for trusted host execution. Choose verification policy and backend explicitly when exposing this API to an operator. See the [integration guide](UNIVERSAL_GUIDE.md).

Treat `result["status"]` as the overall verdict. Inspect check status, exit codes, and report paths for evidence. A missing process exit code means there was no observed exit. The HTML report can be viewed offline and provides separate light and dark palettes. Its text contrast test uses the [W3C minimum contrast criterion](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html).

CI checks core lint and the typed configuration, contract, privacy, and protocol modules. The coverage job measures the full suite and gates combined line and branch coverage of contract and privacy code. Hosted runtime checks and optional integrations have their own evidence.
