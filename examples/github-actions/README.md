# GitHub Actions file-check example

## Install

Install Olyder in an activated Python environment, then run the sample file check from the repository root.

```sh
python -m pip install olyder
python -m olyder verify --spec examples/github-actions/olyder.json --output .olyder/workflow-example
```

For a pull request in your project, copy the starter workflow and spec following the [GitHub Actions guide](../../docs/GITHUB_ACTIONS.md).
