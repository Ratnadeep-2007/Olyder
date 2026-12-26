# Support and troubleshooting

Run `python -m olyder doctor --workspace .` in the affected environment. Follow the `fixes` entries for missing or invalid setup. Doctor checks the project?s default spec and looks for local tools without invoking them. If Docker is installed, use `docker info` to confirm that its daemon is reachable. See the [known limits](KNOWN_LIMITATIONS.md) and [threat model](THREAT_MODEL.md) for scope.

Use `python -m olyder verify --events` to write lifecycle JSON lines to stderr. Stdout still prints the JSON verdict and report paths. Events carry the run ID and bounded lifecycle metadata, without prompts, command arguments, raw output, or environment values. For an executable spec, add `--allow-exec` only after reviewing it. Use `python -m olyder report RUN_ID` from the owning workspace to retrieve stored evidence.

For a bug report, include your Olyder version, OS and Python version, whether the run used host or Docker, the exact command and exit code, and a minimal spec with dummy data. Include the run ID and check IDs. Review diagnostics and any report excerpt for sensitive data before sharing. If an output write failed, check permissions and free disk space, then rerun against the same approved spec.
