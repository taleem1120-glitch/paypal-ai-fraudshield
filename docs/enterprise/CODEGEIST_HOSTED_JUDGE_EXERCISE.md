# Hosted demo — independent reproduction and judge exercise

Status: previous candidate aa6ac484faca4570203440c61e5b95a7dc6605ab passed 43 tests, manifest validation and both UI and server builds (run 49599444425); seven moderate dependency audit findings remain. New revision requires its own CI. No installed-site validation yet.

The exact public sample is displayed in both panels. It is 103 UTF-8 bytes, without a trailing newline. Its expected digest, calculated separately with sha256sum, is f2b234f3691d74850c53c756370f64dc341098647b7b25705fdae2f49b158ba3.

On a disposable test site with the dedicated contest app, create an empty Jira issue, open the synthetic demo, prepare the sample, verify and link. Copy the public receipt to a Confluence synthetic report, verify it, then change one digest character in the report and verify rejection. Restore the original receipt and check again. Compare both references with Rovo if the agent is available. Test editing permission using separate users; do not confuse Jira permission with enterprise original access. A match verifies the fixed public fixture only. No actual original evidence store or custody audit.

Independent SHA-256 check in a trusted terminal:
```sh
printf '%s' '{"synthetic":true,"checkout":"demo-001","currency":"USD","amount":"1850.00","decision":"manual_review"}' | sha256sum
```

The app uses a dedicated synthetic Jira property namespace. The new integration test exercises the actual local fixture resolver, receipt logic and Rovo comparison, with a simulated Jira REST property store. It is not proof of actual Atlassian permissions or installation. Before any submission, confirm account pricing, installation link, live exercise, scope-accurate video and description. No paid resource, commercial or enterprise remote change.
