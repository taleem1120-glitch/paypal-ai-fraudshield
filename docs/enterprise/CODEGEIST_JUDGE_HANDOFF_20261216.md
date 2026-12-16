# Codegeist judge handoff — candidate validation (2026-12-16)

Base: 9aba73ccdd259a68d8cf8b89fb0e7484e6c87afc (offline run 49608044642 succeeded). Change: 31e991dba0a0817757b60b7f1e3082fdc1896816. This branch is isolated, not an approved deployment. The existing hosted CI gate intentionally remains tied to its original approved branch; passing experimental CI does not authorize promotion.

## Judge exercise
1. Select a public fictional case in Jira; link its receipt and refresh.
2. Save a review disposition and copy the review-handoff JSON into the Confluence macro.
3. Recompute the public fixture digest in Confluence.
4. Supply the exact Jira receipt and Confluence handoff to the Rovo action. Expect referenceMatch=match, fixtureReference=match, reportedReview=supplied_unverified; originalBytes, sourceAuthenticity and custody remain not_checked by Rovo.
5. Change the handoff digest or case identifier; expect mismatch. Try malformed, extra or duplicate fields; expect refusal to compare. Revert to the valid handoff.
6. Compare a plain Confluence receipt to demonstrate backward compatibility.

## Judging evidence map
- Technical implementation: actual installed Jira, Confluence and Rovo integration; exact SHA and successful offline CI; live exercise still required.
- Design: coherent handoff formats, explicit uncertainty and human review. Capture actual screenshots.
- Impact: demonstrate reduced ambiguity between fictional investigation references; do not claim field fraud efficacy or quantified time savings without evidence.
- Innovation: reference equality, fixture membership and human disposition are explicitly separated.
- Presentation: record a live end-to-end demonstration under five minutes, with limitations and valid installation instructions.

Official rules: https://codegeist2026.devpost.com/rules . Deadline 22 December 2026 12:00 PST (23:00 Baghdad).

## Release boundaries
No secrets, real case data, new spending, commercial branch modifications or automatic deployment. Candidate must pass offline CI; live registration, cost verification, approved installation, independent judge access, actual Rovo action and public video remain separate gates. Existing seven moderate lock graph findings require review; a high-severity audit pass is not a clean audit. Never infer production or commercial readiness from the synthetic demonstration.
