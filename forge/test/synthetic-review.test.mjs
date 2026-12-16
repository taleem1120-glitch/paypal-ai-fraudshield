import test from "node:test";
import assert from "node:assert/strict";
import {reviewSyntheticEvidence} from "../src/synthetic-review.mjs";
import {fixtureRequest} from "../src/hosted-fixture.mjs";
const ref=fixtureRequest({method:"POST",path:"/forge/cases/pilot"}).body;
const pair=(a,b)=>reviewSyntheticEvidence({jiraReceipt:JSON.stringify(a),confluenceReceipt:JSON.stringify(b)});
test("matching public references point only to fixture check",()=>{
  const r=pair(ref,ref);
  assert.equal(r.referenceMatch,"match");
  assert.equal(r.fixtureReference,"match");
  assert.equal(r.nextStep,"verify_public_fixture_in_panel");
  for(const field of ["originalBytes","sourceAuthenticity","custody"])assert.equal(r[field],"not_checked");
});
test("two identical but unsupported references are not accepted as the public fixture",()=>{
  const altered={...ref,sha256:"0".repeat(64)};
  const r=pair(altered,altered);
  assert.equal(r.referenceMatch,"match");
  assert.equal(r.fixtureReference,"mismatch");
  assert.equal(r.nextStep,"use_builtin_public_fixture_receipt");
});
test("mismatching and malformed references fail closed",()=>{
  assert.equal(pair(ref,{...ref,sha256:"0".repeat(64)}).fixtureReference,"not_checked");
  const r=reviewSyntheticEvidence({jiraReceipt:"private text",confluenceReceipt:JSON.stringify(ref),verified:true});
  assert.equal(r.fixtureReference,"not_checked");
  assert.equal(r.originalBytes,"not_checked");
  assert.ok(!JSON.stringify(r).includes("private text"));
  assert.ok(!JSON.stringify(r).includes(ref.sha256));
});
test("different case with copied digest is not a fixture match",()=>{
  const altered={...ref,case_id:"11111111-1111-4111-8111-111111111111"};
  assert.equal(pair(altered,altered).fixtureReference,"mismatch");
});

const handoff={schema:"fraudshield-synthetic-handoff-v1",case_id:ref.case_id,sha256:ref.sha256,
  decision:"ready_for_handoff",checked_at:"2026-12-15T17:00:00Z"};
test("Rovo accepts the exact Confluence review handoff without authenticating disposition",()=>{
  const r=pair(ref,handoff);
  assert.equal(r.referenceMatch,"match");
  assert.equal(r.fixtureReference,"match");
  assert.equal(r.reportedReview,"supplied_unverified");
  assert.equal(r.originalBytes,"not_checked");
  assert.equal(r.sourceAuthenticity,"not_checked");
  assert.equal(r.custody,"not_checked");
  assert.ok(!JSON.stringify(r).includes(handoff.checked_at));
  assert.ok(!JSON.stringify(r).includes(handoff.decision));
});
test("altered handoff digest and wrong case remain mismatches",()=>{
  for(const altered of [{...handoff,sha256:"0".repeat(64)},
    {...handoff,case_id:"00000000-0000-4000-8000-000000000002"}]){
    const r=pair(ref,altered);
    assert.equal(r.referenceMatch,"mismatch");
    assert.equal(r.fixtureReference,"not_checked");
    assert.equal(r.reportedReview,"supplied_unverified");
  }
});
test("malformed review handoffs never fall back to successful comparison",()=>{
  for(const invalid of [JSON.stringify({...handoff,decision:"fraud_confirmed"}),
    JSON.stringify({...handoff,checked_at:"invalid"}),
    JSON.stringify({...handoff,verified:true}),
    JSON.stringify(handoff).replace('"decision":','"decision":"needs_corroboration","decision":')]){
    const r=reviewSyntheticEvidence({jiraReceipt:JSON.stringify(ref),confluenceReceipt:invalid});
    assert.equal(r.referenceMatch,"not_checked");
    assert.equal(r.fixtureChecks.confluence,"invalid");
    assert.equal(r.reportedReview,"not_supplied");
  }
});
test("Jira input remains receipt-only; plain Confluence receipts remain compatible",()=>{
  assert.equal(pair(handoff,ref).referenceMatch,"not_checked");
  assert.equal(pair(ref,ref).reportedReview,"not_supplied");
});
