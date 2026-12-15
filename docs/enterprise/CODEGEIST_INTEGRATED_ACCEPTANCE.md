# Codegeist integrated acceptance and dependency triage — 2026-12-15

Parent 72313aa2672a233d12f9c2f4f20d00d38b5041bf; offline workflow 49561189335 job 152601023371 completed successfully:
37/37 tests, locked install, high-severity audit threshold, manifest validation and bundle.
The same run reported 7 moderate npm findings from the Forge SDK dependency chain, rooted in css-what advisories GHSA-4x64-245j-54h4, GHSA-2xp8-p559-r942 and GHSA-9j36-46c5-8qff. Patched css-what 8.1.0 is a major change from the installed chain. The automated recommendation would downgrade @forge/bridge to 5.5.0. Do not force it. See https://community.developer.atlassian.com/t/forge-dependencies-reporting-six-moderate-vulnerabilities-css-what-december-2026/104678 (community report, not vendor assurance).

This commit enables the existing complete regression, PostgreSQL, packaged API boundary, Python dependency audit and Trivy tests for the isolated engineering branch. Existing thresholds are unchanged. The engineering run logs generated evidence digests instead of adding artifact uploads. Other branch conditions are preserved. Offline CI now bundles the Rovo handler for Node 22 separately, executes a synthetic comparison against the compiled export, and logs matched dependency bytes from esbuild metafiles for both browser and Node output. Static footprint evidence does not establish exploitability or represent Forge's actual deployment bundler. No vulnerability is marked fixed on that basis.

No live service, registration, user credentials, production deployment or paid resources requested. CI results for this revision pending. Live judge onboarding and hosting are still blocked.
