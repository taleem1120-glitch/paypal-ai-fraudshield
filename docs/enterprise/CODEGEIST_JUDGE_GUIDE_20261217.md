# FraudShield Enterprise X — Codegeist judge guide and video script

Updated 17 December 2026. Contest-only public synthetic demonstration.
App ID: 1e1362f3-803b-4f7b-bc12-b1807df60a75
Source revision: c4ab958833dcc9b87aabc6c8a227f5fbeb940916
Forge production release: 2.0.0; same candidate tested in staging as 2.1.0.
Production deployment and distribution link creation were observed. Installation from the distribution link and production smoke tests are still pending; this is not an assertion that judges can already install successfully.

## Installation and configuration for judges
1. Use the full signed installation URL supplied in the contest entry. Do not regenerate it or strip its query parameters. Sign in as an administrator of a permitted Atlassian Cloud test site. Check the site's plan and usage limits before installing; no paid upgrade is required by the application itself. Use a test site, not operational investigations.
2. Select the test site, review permissions (read/write Jira issue properties), and install into Jira. Connect Confluence as well for the complete handoff. A Rovo-enabled site with access to agents is needed for the AI portion.
3. Open a new test Jira issue. Use the app/panel selector if needed and open **FraudShield synthetic evidence demo**. If multiple versions are installed, use the production panel and verify the installation environment. No external service credentials are needed by this synthetic release.
4. Select **Disputed checkout**. Review its fictional fixture, select its receipt, and use **Verify and link**. Use **Verify linked fixture** to recheck the bytes. Choose **Ready for handoff** and copy the generated review-handoff JSON. Also copy the plain linked receipt JSON.
5. Create a Confluence test page. Insert the **FraudShield synthetic evidence report** macro, configure it with the copied handoff JSON, publish the page and click **Verify public fixture**. Confirm the green matching-fixture message. The transferred review is explicitly unverified.
6. Open Ask Rovo, use the agent selector, search for **FraudShield Evidence Assistant** and select it. Ask it to invoke `fraudshield-compare-receipts` using the exact two JSON inputs copied above. Expect reference match and fixture match, with reportedReview=supplied_unverified. Original bytes, custody, and source authenticity remain not_checked by the comparison action.
7. For a negative test, change the first character of the Confluence SHA-256 digest from f to e, leaving all other fields unchanged. Ask the agent to compare again. Expect digest_mismatch and review_references_before_linking. Do not change the saved issue or page. The original SHA-256 is f2b234f3691d74850c53c756370f64dc341098647b7b25705fdae2f49b158ba3.
8. Optional: try Account-change review and Withdrawal-fee complaint in separate test issues; use fictional content only. Missing or malformed inputs must not produce fabricated evidence.
9. If the agent is unavailable, verify Rovo access with the test site's administrator; Jira and Confluence are separately demonstrable. Do not upgrade to a paid plan solely for this demo. Contact support at the address on the installation page.

## Submission description
FraudShield Enterprise X is a Forge-native evidence-reference review and handoff demonstration for investigation teams. It bridges Jira, Confluence and a purpose-built Rovo agent to separate reference agreement, verification against known public fixture bytes, and unverified human review notes. Three fictional scenarios let reviewers exercise positive and negative cases without exposing real evidence. Strict JSON validation and explicit uncertainty help avoid treating matching references as proof of authenticity or fraud. The Rovo action identifies mismatched, missing and malformed references and recommends next steps instead of issuing verdicts. The application uses Jira issue properties and Confluence macro configuration; the contest manifest declares no external egress. It is a synthetic demonstration, not an enterprise custody system or certified fraud detector.

## Video — target 4 minutes 20 seconds (English narration or captions)
Record actual screens; do not show credentials, signed distribution URL, private information or unrelated projects. Use a test site, ideally a verified production installation. If using staging footage, label it accurately. Show the actions and resulting messages, not just slides.

- 0:00–0:25 — Title / problem. "FraudShield Enterprise X helps reviewers avoid confusing a matching evidence reference with verified evidence. This Forge demonstration uses fictional investigation cases only."
- 0:25–1:20 — Jira. "I select a disputed checkout, review the public fixture, verify and link its SHA-256 receipt, and record a review disposition. The review is a mutable note, not a signed custody record." Show linking, re-verification and copying JSON.
- 1:20–2:05 — Confluence. "I transfer the review handoff into the report macro and verify the public fixture independently in this view. The green result confirms fixture byte equality, while the transferred reviewer disposition remains unverified."
- 2:05–3:20 — Rovo. "Our Forge agent compares exact references through its read-only action. Correct inputs match. If one digest is changed, the action reports a mismatch and recommends resolving it before linking. Even matching false digests do not match the built-in fixture." Show positive and negative responses, as time permits.
- 3:20–3:55 — Engineering evidence. "The staging candidate passed local tests and Forge lint. A dependency update resolved six moderate npm audit findings; the subsequent audit found zero known vulnerabilities at the time. Live staging checks covered Jira, Confluence and Rovo. This does not establish independent security certification." Show sanitized results or telemetry; do not imply all five action invocations were individually logged.
- 3:55–4:20 — Closing. "FraudShield brings consistent evidence-reference review into the tools teams already use. It supports human investigation, not automated fraud verdicts. Thank you for reviewing our Codegeist demonstration."

## Evidence and release gates
- Before dependency update: 80/80 local tests and clean lint; after update: no reported test failures and clean lint; npm audit zero known vulnerabilities (17 Dec 2026), React peer dependency warnings noted.
- Staging UI: five Rovo acceptance responses, one action invocation corroborated by telemetry; post-update Rovo mismatch response, Jira and Confluence fixture checks successful.
- Pending: signed-link installation and production smoke test, public video upload, contest form and submission confirmation. No independent security audit or validated real-world fraud benchmark. Do not label any pending item as completed.

Privacy: [Privacy policy](../../PRIVACY-CODEGEIST.md). Terms: [Terms of use](../../TERMS-CODEGEIST.md).
