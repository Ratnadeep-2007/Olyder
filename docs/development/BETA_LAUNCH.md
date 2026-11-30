# Olyder beta launch plan

## Start with one pull request

**Olyder helps developers verify AI-written code against their own acceptance
criteria.** It runs existing checks and shows which requirements have passing
evidence. Core verification runs locally without a model API key.

Invite five developers who already use coding agents and have a working test
command. Ask each to try Olyder on one real PR. Focus on repeat use before
expanding distribution.

## Use two examples

1. **ClipVault shows why the evidence matters.** In a pilot using Olyder
   0.4.0, one report recorded a passing GUI build alongside a failed lifecycle
   check whose output showed a Windows policy denial. In a separate run, both
   commands passed and the overall verdict still needed review. The pilot used
   zero model calls. It measured neither time saved nor defects prevented.
   ClipVault still needs manual desktop evidence and has a background suite
   that was outside the pilot contract.
2. **The cart example gives people something they can run.** The README's
   35-second GIF shows the failing discount test and the passing result after
   the fix under the same specification. Use the separate file-only example
   to reproduce a passing check with an unresolved mandatory requirement.
   [Cart example](../../examples/demo-app/) · [Case study and incomplete verification example](../CLIPVAULT_CASE_STUDY.md)

Send readers to the GitHub quickstart. The PyPI beta can be tried with Python
3.11 or newer using `python -m pip install olyder==0.5.0b2`, followed by
`python -m olyder demo`. The report summary from this patch requires a checkout
containing the patch or a subsequent release. The reusable workflow in this
checkout pins Beta 2 and runs the published package.
[GitHub quickstart](https://github.com/Ratnadeep-2007/Olyder#quick-start) · [PyPI beta](https://pypi.org/project/olyder/0.5.0b2/)

## Two-week rollout

| When | Action | Evidence to capture |
| --- | --- | --- |
| Prepare | Review the cart GIF and sanitized ClipVault case study. Have early testers try the quickstart in clean environments. | Minutes to the first report and where setup needed help. |
| First PR | Invite five developers individually. Ask each to connect one existing test to one requirement on a real PR. Review the test command before enabling execution. | Olyder version, time from install to first report, whether setup was unassisted, and the first point of friction. |
| Second PR | Ask participants to try the next PR. Offer a mandatory manual requirement as a follow-up. Where practical, compare the same tests in plain CI and Olyder against the same revision. | Repeat runs, whether a teammate used the report in review, and what decision it helped them make. |

Initial targets are three unassisted first project reports, two second-PR runs,
and one teammate who uses the report in review. These are pilot targets.
If setup is the bottleneck, fix onboarding. If people complete a first run
and stop, ask what evidence they needed during review.

Invitation to send individually:

> I’m testing Olyder, a local tool that connects existing tests to acceptance
> criteria on AI-written changes. Would you connect one existing test to one
> requirement and try it on your next PR? I’d like to know how long it took
> to get a report, where setup got in the way, and what the report helped you
> decide. The quickstart and demo are on GitHub.

For each participant, record a pilot ID, operating system, Olyder version,
minutes to first report, setup help needed, first point of confusion,
second-PR use, and reviewer use. Record what they could decide from the
report. Ask before sharing project names, quotes, or report excerpts.

In GitHub's About section, use **Local acceptance checks for AI-generated code**
and topics such as `ai-coding-agents`, `acceptance-testing`, `verification`,
and `github-actions`. Use GitHub Insights → Traffic to see which links bring
visitors. Use pilot feedback to measure adoption. Consider Show HN once new
users can reproduce the demo and first reports without help and at least two
have used Olyder on a second PR. Link to the runnable project. Save MCP Registry
submission for after a clean client install has been reproduced. Report a
merge gate only for repositories where the check was actually required.
[GitHub topics](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/classifying-your-repository-with-topics) · [GitHub traffic](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-traffic-to-a-repository) · [Show HN guidelines](https://news.ycombinator.com/showhn.html) · [Official MCP Registry](https://registry.modelcontextprotocol.io/)

## LinkedIn draft

> The ClipVault build passed. Its lifecycle test couldn't run.
>
> I ran Olyder on ClipVault, a Windows clipboard utility I’m working on. One
> report showed a successful build and the Windows policy error that stopped
> the lifecycle test. In another run, both commands passed and the verdict
> still needed review. The useful part was seeing exactly what evidence we had
> before calling the change ready.
>
> I made a smaller example you can run locally. It shows an existing test
> catch a broken checkout discount, then pass after the fix. No AI API key
> needed. If you use a coding agent, try Olyder on one PR and tell me where
> setup or the report got in your way.

Public sources checked on 29 November 2026. The ClipVault summary is based on
the local evaluation. Review the case study and any report excerpt before
sharing. Use sample output or remove local paths, private run IDs, and command
output that contains project data.
