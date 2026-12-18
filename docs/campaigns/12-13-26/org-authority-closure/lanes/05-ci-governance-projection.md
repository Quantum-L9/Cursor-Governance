# Lane 5 — CI governance projection

Core `resolve-governance` loads the six control documents from the bundled
defaults. `consumer_workspace_dependency` is false. The six local files are
projections of `l9-ci-core` `afbaa1aab457683d71fa75f3dd9543b7eafaebed`.

Local `execution-profiles.yaml` keeps `strict: true` as a stricter overlay.
Local `quality-thresholds.yaml` keeps the local classification filename.
`validate_ci_governance_projection.py` refuses a local edit that does not match
`PROJECTION.json`.

`semgrep-finding-policy.yaml` and `semgrep-identity-map.yaml` stay local
classification and say they do not define organization policy.
