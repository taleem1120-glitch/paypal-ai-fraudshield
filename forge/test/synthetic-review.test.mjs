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
