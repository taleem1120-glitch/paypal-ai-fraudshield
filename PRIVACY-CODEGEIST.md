# FraudShield Enterprise X — Privacy Policy (Codegeist demonstration)

Effective: 17 December 2026

**Operator:** Taleem Alhaj, independent developer working under the ATHARNEX project name. Contact: taleem1120@gmail.com.

## Scope
This notice covers only the Forge-hosted public synthetic demonstration of FraudShield Enterprise X distributed for Codegeist evaluation. It does not cover other ATHARNEX products or commercial/enterprise implementations. The demo is not intended to receive real case evidence, personal data, account credentials, payment card details or confidential information. Use the built-in fictional cases only.

## Information processed and stored
- The Jira panel processes the current issue identifier and public synthetic case references (case UUID and SHA-256 digest). It saves a synthetic receipt and a mutable review disposition with a verification timestamp in Jira issue properties.
- The Confluence macro processes the configured receipt or synthetic review handoff. Its configuration is stored in Confluence and displayed to authorized page readers. Do not put personal or confidential information in the configuration.
- The Rovo agent processes supplied receipt/handoff JSON and may receive authorized contextual information through Atlassian Rovo. Its comparison action is read-only and compares references against built-in public fixtures. The action does not retain a separate copy of its inputs.
- The Forge manifest requests read and write access to Jira issue properties. The reviewed demonstration manifest declares no external egress and the demonstration application does not intentionally copy personal information to an independently operated database or analytics service.
- Atlassian separately processes account, site, product, chat, operational and diagnostic information under its own policies and applicable customer agreements. This notice does not control Atlassian's processing, retention or access settings.

## Purpose and access
Information is used to demonstrate reference matching, public fixture verification and reviewer handoff, to test application functionality and to troubleshoot issues. Jira and Confluence permissions govern access to issue properties and page content. Rovo users should review their organization's AI settings before use. A matching digest does not authenticate an evidence source or reviewer, prove custody or establish fraud.

## Retention and deletion
Synthetic references and review notes remain in the relevant Jira issue properties or Confluence configuration until replaced or removed. The application does not promise automatic deletion or deletion of Atlassian backups, chat history or platform logs. Administrators can manage access and remove application content using applicable product tools; contact the operator for assistance with the app-specific properties. Uninstalling the app may not delete all content. For Atlassian-managed data, use the applicable Atlassian administrative and privacy procedures.

## Personal information and support
The demonstration does not intentionally collect or store personal data as application records. Users must not submit personal data; if submitted contrary to these instructions, information could remain in the relevant Atlassian content or chat history. Support emails necessarily contain the sender's contact information and any information voluntarily supplied; they are handled separately to respond to the request. Please report accidental disclosure promptly to the operator and your site administrator. Do not email real evidence or secrets.

## Security and changes
The demo validates receipt formats and uses SHA-256 for public fixture comparison. No claim of independent security certification, enterprise custody or production forensic readiness is made. This notice may be updated as the demonstration changes. Privacy questions and requests: taleem1120@gmail.com.

See also [Terms of use](TERMS-CODEGEIST.md).
