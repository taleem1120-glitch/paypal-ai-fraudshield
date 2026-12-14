# Forge local storage evaluation

Verified on 2026-12-14 for the commercial Codegeist branch.

| Check | Evidence |
| --- | --- |
| Forge CLI | Installed 16.1.0 on Node 24.22.3. The CLI help lists `--local-storage`. |
| SDK registry | Latest published KVS 2.1.4 and SQL 4.0.12. The current manifest requires neither SDK. |
| Docker | Client 29.9.2 and Compose 2.40.3 were present. The daemon socket returned permission denied. |
| Tunnel | `forge tunnel --local-storage --non-interactive` produced no output before the 12-second timeout. No emulator started and no hosted storage was exercised. |
| Existing authority | The manifest uses a remote resolver for Jira and Confluence and Jira issue properties for the visible receipt. Evidence bytes, current role checks and audit events reside in the enterprise API and PostgreSQL. |
| Free infrastructure | Further Neon and Databricks access, capacity and permitted use were unverified in this run. Neither was used to emulate Forge SQL. |

Atlassian documents this feature as EAP. KVS, Secret Store and Custom Entity
Store share a Docker emulator. Forge SQL has a separate emulator. The published
minimums are CLI 16.0.0 and the SDK for the chosen store, KVS 2.1.3 or SQL
4.0.11. For a tunnel, verify deployment and installation on the authorized
development site as well as Docker and Compose. The current app makes no
KVS or SQL SDK calls. A storage emulator would not exercise its existing remote
database, tenant isolation or Jira issue property operations.

| Product | Applicability |
| --- | --- |
| FraudShield Enterprise X | Direct Forge integration. Evaluate local storage only when a feature actually requires installation-scoped Forge storage. Preserve the current remote evidence authority and role checks. |
| EvidenceForge X, EvidenceForge Video, SignalTrace | Keep original evidence, archive recovery and custody verification local. A future Atlassian adapter could exchange minimal references under the existing authorization model. |
| ProofGap X Enterprise, ProofGap Cite | Keep the analysis core and CLI portable. Reassess only for a separately scoped Jira or Confluence workflow. |
| FraudShield AI, FraudShield Voice | Their model and voice paths do not depend on Forge. |
| ATHARNEX Core and Software Factory | Keep PostgreSQL and CI verification separate from Forge SQL. Track emulator and hosted test evidence separately. |
| Dimension X, Transcend Security Guard X, ATHARNEX Security Guard and other unresolved repositories | No storage change. Exact repository, branch and architecture require verification before integration. |

For a future installation-scoped feature, declare only its required storage
scope or SQL module on an isolated development branch. Seed fictional tenants,
investigators, receipts and secrets. Exercise clean start, interrupted migration,
concurrent writes, restart, recovery and cross-tenant denial. Record host and
SDK versions and repeat applicable controls on the authorized hosted test site.
The December 15, 2026 event is upcoming as of this verification.

- [Storage and local setup](https://developer.atlassian.com/platform/forge/storage/)
- [Tunneling](https://developer.atlassian.com/platform/forge/tunneling/)
- [Tunnel command](https://developer.atlassian.com/platform/forge/cli-reference/tunnel/)
- [Forge SQL](https://developer.atlassian.com/platform/forge/storage-reference/sql/)
- [Forge KVS](https://developer.atlassian.com/platform/forge/storage-reference/kvs/)
- [EAP announcement](https://community.developer.atlassian.com/t/forge-local-storage-mocks-are-now-in-eap/104338)
