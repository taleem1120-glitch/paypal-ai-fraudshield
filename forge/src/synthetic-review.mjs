import {reviewEvidence as compare} from "./receipt-review.mjs";
import {parseReceipt,sameReceipt} from "./receipt.mjs";
import {fixtureReceipt} from "./hosted-fixture.mjs";
import {findCase} from "./fixture-data.mjs";
import {parseReportReference} from "./handoff-record.mjs";

function inspect(text) {
  if(text===undefined||text===null||text==="")return {state:"missing"};
  try{
    const ref=parseReceipt(text);
    const expected=fixtureReceipt(ref.case_id);
    if(!expected)return {state:"unknown_case"};
    return {state:sameReceipt(ref,expected)?"match":"digest_mismatch",item:findCase(ref.case_id)};
  }catch{return {state:"invalid"};}
}
// Compare public references; no source authentication or custody assertion.
export function reviewSyntheticEvidence(payload) {
  // Confluence accepts both plain receipts and review handoffs. Normalize only
  // the reference; never endorse or echo the reported disposition or check time.
  let reportInput=payload?.confluenceReceipt;
  let reportedReview="not_supplied";
  if (typeof reportInput==="string" && reportInput!=="") {
    try {
      const report=parseReportReference(reportInput);
      if(report.reportedDecision!==null) {
        reportInput=JSON.stringify(report.receipt);
        reportedReview="supplied_unverified";
      }
    } catch {
      // Preserve malformed input so the original comparison fails closed.
    }
  }
  const result=compare({jiraReceipt:payload?.jiraReceipt,confluenceReceipt:reportInput});
  const jira=inspect(payload?.jiraReceipt), report=inspect(reportInput);
  const fixtureReference=result.referenceMatch==="match" ? (jira.state==="match"?"match":"mismatch") : "not_checked";
  const nextStep=fixtureReference==="match"?"verify_public_fixture_in_panel":
    fixtureReference==="mismatch"?"use_builtin_public_fixture_receipt":"review_references_before_linking";
  const reviewSteps=[];
  if(jira.state!=="match")reviewSteps.push("Review the Jira reference: "+jira.state+".");
  if(report.state!=="match")reviewSteps.push("Review the Confluence reference: "+report.state+".");
  if(result.findings.includes("case_id_mismatch"))reviewSteps.push("Resolve the case identity conflict before linking.");
  if(result.findings.includes("digest_mismatch"))reviewSteps.push("Resolve the digest conflict against the selected public case.");
  if(fixtureReference==="match")reviewSteps.push(...jira.item.steps);
  return {...result,fixtureReference,fixtureChecks:{jira:jira.state,confluence:report.state},
    reviewSteps,reportedReview,scope:"public_synthetic_references_only",nextStep};
}
