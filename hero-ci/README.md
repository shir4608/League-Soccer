# HERO CI (isolated branch)
The HERO source was recovered from the authorized archive chain, not the
League-Soccer master branch. To initialize, create a GitHub Release tagged
`hero-ci-base-023` and upload the exact `HERO-0.0.23-CI-Baseline.zip` file
(SHA-256 6db18d026c8a6816a43dc25a0fc4929aa6221a47d6cbdc39809d5414dd271c62).
Then rerun HERO Native Motion CI on hero-native-motion-024. The baseline
and Godot binary are cached; no local re-download or conversion is necessary.
The workflow validates all nine native files against their audited blob SHAs,
packages the patch, installs and rolls back it, and runs regression tests.
Only successful tests publish the patch artifact. Logs are uploaded separately.
For future versions update overlay, baseline, manifest version and test list.
The archive contains source and assets; do not publish it in other repositories
without permission. The original match engine remains untouched.
