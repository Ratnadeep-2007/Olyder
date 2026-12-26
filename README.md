# Olyder

**Coding agents build. Olyder verifies.**

Give the skill to your coding agent. It drafts the acceptance checks from
your task, you approve them once, and Olyder runs them deterministically —
pass, fail, or blocked, with the raw exit codes and output as evidence.
The agent never grades its own homework. The same checks also run on your
machine, from an editor, or on a GitHub pull request.

[![PyPI](https://img.shields.io/pypi/v/olyder)](https://pypi.org/project/olyder/)
[![CI](https://github.com/Ratnadeep-2007/Olyder/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Ratnadeep-2007/Olyder/actions/workflows/ci.yml)
[![Apache 2.0 license](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

[Try it](#quick-start) · [Verify your repo](#verify-your-repository) ·
[Install the skill](#install-the-olyder-skill) · [Run it on a pull request](#run-it-on-a-pull-request)
· [Use it with an AI assistant](docs/AI_ASSISTANTS.md)

[![35-second cart replay: a broken discount fails the existing test, then passes after the fix under the same acceptance spec](docs/assets/cart-replay.gif)](#see-a-real-test-catch-a-regression)

See how a Windows pilot separated a passing build from requirements that
still needed evidence. [ClipVault case study](docs/CLIPVAULT_CASE_STUDY.md)

## Quick start

Activate a Python 3.11+ virtual environment and install
[Olyder from PyPI](https://pypi.org/project/Olyder/).

```sh
python -m pip install olyder
python -m olyder demo
```

Using a coding agent? Install the skill into your project (one command;
`codex`, `antigravity`, and `opencode` work the same way), then ask your
agent to use it. The agent drafts the checks, you approve them once, and
Olyder verifies the result with evidence.

```sh
python -m olyder setup claude
```

> Use the Olyder skill for this task: draft the acceptance checks, show me
> the list for approval, then build and verify. Report the verdict with
> each check's exit code and output.

Open `.olyder/demo/pass/report.html` to see the verdict and the two checks
behind it. The demo runs offline after installation and needs no API key.
Use `python -m olyder demo --fail` to see a failed check in
`.olyder/demo/fail/report.html`.
Run `python -m olyder --version` to confirm the installed version.

For a new virtual environment, run `python -m venv .venv`, then activate it
with `source .venv/bin/activate` on macOS or Linux, or
`.\.venv\Scripts\Activate.ps1` in PowerShell.
In PowerShell you can also use `.\.venv\Scripts\python.exe` in place of
`python` in the commands above.
On Ubuntu without a `python` command, use `python3 -m venv .venv` before
activating the environment.

## See a real test catch a regression

A cart should charge **75** after a 25% discount on a price of 100. The
[cart-pricing example](examples/demo-app/) runs the same acceptance spec
against a broken calculation and its fix.

| Change | What the tests found | Verdict |
| --- | --- | --- |
| Discount disabled | `test_discount` gets 100 when it expects 75 | Failed |
| Discount restored | All three pricing tests pass | Passed |

From an Olyder checkout with the package installed, run:

```sh
python examples/demo-app/replay_regression.py
```

The replay uses a temporary copy and makes zero model calls. Compare
`report.html` in `.olyder/pricing-proof/discount-regression/` and
`.olyder/pricing-proof/discount-fixed/`. Both reports record the same spec
hash, so you can see that the requirements held steady while the code changed.
You can also launch the replay with `python3` when that interpreter has Olyder
installed.

## Verify your repository

Put an `olyder.json` file at your project root and run the commands from that
directory. Start with one condition that matters for the change you're making.
This example checks for the exact text
`## Install` in the project README. A file check matches text anywhere in
the file. Use a command check if you need to validate the document's structure.

```json
{
  "goal": "Readers can find the installation section",
  "checks": [
    {"id": "install-docs", "type": "file", "path": "README.md", "contains": "## Install"}
  ]
}
```

```sh
python -m olyder plan
python -m olyder verify
```

### Read the result

Open `.olyder/report.html` and look under **Acceptance tests**. If
`install-docs` failed, the **Evidence** column tells you what Olyder checked.
Add the missing text to the project README and run verification again.
To keep both reports, give each run a separate output directory, such as
`python -m olyder verify --output .olyder/after-fix`.

![Olyder's HTML report marks install-docs as failed and says the text did not match in README.md](docs/images/readme-check-report.png)

The report directory also contains `report.md` for reviews and `report.json`
for tools.
Reports put check outcomes and unresolved mandatory requirements near the top.
The CLI exits with code `0` for passed verification, `1` for failed or blocked
verification, and `2` for usage or configuration errors. Read the JSON
status and check evidence to distinguish failed checks from blocked checks. Execution coverage is the share of declared checks
reported as passed or failed. A command may exit before its assertions run.

### Use a test you already run

Add a command check to the `checks` array when the requirement is about
behavior, such as a discount calculation or a generated document containing
an expected field. Use the command you already run in the project. The
Python interpreter in this example needs pytest and your test dependencies.

```json
{"id": "unit-tests", "type": "command", "argv": ["python", "-m", "pytest", "-q"]}
```

If Windows picks a different Python, replace the first `argv` item with the
full path to the interpreter that has pytest installed. Use forward slashes
in the JSON path, for example `C:/work/project/.venv/Scripts/python.exe`.

Review configured commands before running `python -m olyder verify --allow-exec`.
File checks run by default. HTTP and optional Playwright browser checks need
`--allow-exec`, and non-local URLs need `--allow-network` as well. See the
[scenario examples](docs/EXAMPLES.md) for browser and staging checks.

## Run it on a pull request

1. Add the `olyder.json` that you ran locally to your branch.
2. Add the workflow from the [GitHub Actions guide](docs/GITHUB_ACTIONS.md).
   Start with a file check. For a test suite that needs dependencies, run
   Olyder in the same CI job that installs them.
3. Open a pull request. Look for the verdict in the job summary and download
   the `olyder-report` artifact for the evidence. Keep the check on later PRs
   if it catches something you care about reviewing.

## Install the Olyder skill

After installing the CLI, run the setup command for your editor from the
project root.

| Where | How to start |
| --- | --- |
| Add local or CI verification | `olyder verify` and a checked-in `olyder.json`. Use the [GitHub Actions starter](docs/GITHUB_ACTIONS.md) for pull requests |
| Coordinate an existing coding agent | Use a [detached task](docs/COORDINATION.md) to submit, verify, and approve a specific revision |
| Integrate a tool or application | Python [SDK](docs/UNIVERSAL_GUIDE.md) or read-only-by-default stdio `olyder mcp` |
| Connect a compatible ACP editor | Optional [ACP v1 bridge](docs/ACP_BRIDGE.md) via `olyder[acp]` |
| Review evidence with another model | `olyder verify --ai` with a configured OpenAI-compatible endpoint |
| Run bounded correction attempts | Configured Codex, OpenCode, Claude, or executable adapter with explicit builder permissions and a reviewed [Docker sandbox](docs/UNIVERSAL_GUIDE.md) |
| **Codex** | Run `python -m olyder setup codex` from your project root. [Codex setup](docs/UNIVERSAL_GUIDE.md#use-olyder-in-codex) |
| **Google Antigravity** | Run `python -m olyder setup antigravity` from your project root. [Antigravity setup](docs/ANTIGRAVITY.md) |
| **OpenCode or Claude Code** | Run `python -m olyder setup opencode` or `python -m olyder setup claude`. [Editor setup](docs/UNIVERSAL_GUIDE.md#quick-global-editor-setup) |

`olyder doctor` reports local capabilities. Skills can be installed repeatedly
and preserve customized files unless you pass `--force`.
See the [integration guide](docs/UNIVERSAL_GUIDE.md) for configuration, execution
permissions, resuming runs, and reports. The [scenario examples](docs/EXAMPLES.md)
cover browser, staging, and data workflows.

Use `python -m olyder doctor` to check local capabilities. Add `--global` to
an editor setup command to install the skill for all your projects.
If your editor's terminal can't launch `olyder`, ask the agent to use
`python -m olyder` from the environment where you installed the package.

With an `olyder.json` in the project, try this prompt in your editor.

> Use the Olyder skill to verify this project. Show me which checks failed
> and where to open the report.

For tool integrations, see the [Python SDK and MCP guide](docs/UNIVERSAL_GUIDE.md)
and the [optional ACP bridge](docs/ACP_BRIDGE.md). The integration guide also
covers optional model review and bounded repair attempts.

### Claude Code plugin preview

With the Olyder CLI installed, load the skill from this checkout using
`claude --plugin-dir .` and invoke `/olyder:olyder` in Claude Code. The
checkout also defines a local marketplace:

```sh
claude plugin marketplace add ./
claude plugin install olyder@olyder-marketplace
```

[Claude Code plugin guide](https://code.claude.com/docs/en/plugins/create-marketplace)

## Trust and validation

- **Read the evidence.** Exit `0` means the declared checks passed. Exit `1`
  means a check failed or acceptance is unresolved. Exit `2` means a CLI or
  configuration error. The JSON report distinguishes failed and blocked checks.
- **Collect the current report.** Use a fresh `--output` directory per run in CI.
  A configuration error can leave older reports in place. When using `--spec`
  from another directory, the default output is relative to where you ran Olyder.
- **Choose which code can run.** Local checks and builder runs in host mode
  share the host's permissions. Use external isolation for untrusted code.
  Review test output and optional browser traces before sharing reports.
- **Know what the verdict covers.** It covers the declared checks in the
  recorded environment. An optional model review can assess that evidence.
  A failed deterministic check stays failed.

CI runs on Linux, macOS, and Windows. See [known limits](docs/KNOWN_LIMITATIONS.md),
the [threat model](docs/THREAT_MODEL.md), and the [release checks](docs/PYPI_RELEASE.md).
The [verification benchmark](docs/BENCHMARK_V05.md) and
[99-scenario test report](docs/QA_99.md) explain what was tested.

## Contribute

Try Olyder on a change in your own repo. If setup trips you up or a verdict
surprises you, share a small spec and a report with private data removed in
the [issue tracker](https://github.com/Ratnadeep-2007/Olyder/issues/new/choose).
For local development and contribution ideas, see the
[contributing guide](CONTRIBUTING.md).

[Apache License 2.0](LICENSE) · [Changelog](CHANGELOG.md)
