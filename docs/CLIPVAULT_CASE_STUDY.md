# When a passing build leaves a release question open

ClipVault is a Windows clipboard utility. Its early Olyder pilot connected
existing build and lifecycle checks to the project's acceptance requirements.
The follow-up used Olyder 0.4.0. Verification used zero model calls.

| What happened | What the evidence established |
| --- | --- |
| Both automated commands passed in an early run. | Olyder returned `needs_review`. In the later contract, real desktop behavior still needed manual evidence. |
| Two runs stopped before executing checks. | The integrity guard fired. The available records did not establish what triggered it. |
| The GUI build passed in two later runs. | The lifecycle check was marked failed. Its command output showed that Windows Application Control prevented the test executable from running. |
| PowerShell stopped both script invocations in a follow-up. | The report still showed 100% execution coverage because both invocations had started. The check output was needed to tell that no assertions ran. |

The pilot showed where the evidence ended. A passing build covered the build.
The lifecycle and real desktop behavior had their own evidence gaps. An
additional background test suite was outside the pilot contract. The pilot
measured neither time saved nor defects prevented.

The development checkout now puts check outcomes and unresolved mandatory
requirements at the top of the HTML and Markdown reports. An external
wrapper can still report an execution problem as a nonzero exit, so inspect
its output before deciding whether a test assertion failed.

## Try an incomplete verification

In a disposable project, create a `README.md` containing the heading
`## Install`. Save this as `olyder.json` beside it:

```json
{
  "schema_version": 2,
  "goal": "Document setup and verify desktop interaction",
  "checks": [
    {"id": "installation", "type": "file", "path": "README.md", "contains": "## Install"}
  ],
  "requirements": [
    {"id": "docs", "text": "Setup is documented", "acceptance_check_ids": ["installation"]},
    {"id": "desktop", "text": "A reviewer checks a real desktop session", "acceptance_check_ids": []}
  ]
}
```

Run `python -m olyder verify` from the sample project. The file check passes
and the overall verdict is `needs_review` with exit `1`. To see the new report
summary, install the development checkout with `python -m pip install -e .`
from the Olyder repo before running the sample. That report shows one of two
mandatory requirements with passing evidence and lists `desktop: No checks linked`.
The example uses file checks and needs no execution grant or model credentials.

For a failed test followed by a passing fix, run the [cart replay](../examples/demo-app/).
