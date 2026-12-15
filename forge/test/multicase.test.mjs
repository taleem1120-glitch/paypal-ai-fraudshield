import test from "node:test";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {CASES,findCase} from "../src/fixture-data.mjs";
import {fixtureReceipt,fixtureRequest} from "../src/hosted-fixture.mjs";
import {lookupReceipts,verifyStored} from "../src/verification.mjs";
import {reviewSyntheticEvidence} from "../src/synthetic-review.mjs";
const compare=(a,b)=>reviewSyntheticEvidence({jiraReceipt:JSON.stringify(a),confluenceReceipt:JSON.stringify(b)});
test("catalog is immutable with three distinct public case IDs and digests",()=>{
  assert.equal(CASES.length,3);
  assert.equal(new Set(CASES.map(c=>c.id)).size,3);
  assert.equal(new Set(CASES.map(c=>fixtureReceipt(c.id).sha256)).size,3);
  for(const c of CASES){
    assert.equal(JSON.parse(c.text).synthetic,true);
    assert.equal(fixtureReceipt(c.id).sha256,createHash("sha256").update(c.text).digest("hex"));
    assert.ok(Object.isFrozen(c)&&Object.isFrozen(c.steps));
    assert.equal(findCase(c.id),c);
  }
  assert.equal(findCase("constructor"),null);
});
test("all cases resolve and verify on both surfaces",async()=>{
  for(const c of CASES){
    const ref=fixtureReceipt(c.id);
    assert.deepEqual(await lookupReceipts(fixtureRequest,c.id),[ref]);
    for(const surface of ["jira","confluence"])assert.ok(await verifyStored(fixtureRequest,ref,surface));
    const result=compare(ref,ref);
    assert.equal(result.fixtureReference,"match");
    assert.deepEqual(result.fixtureChecks,{jira:"match",confluence:"match"});
    assert.deepEqual(result.reviewSteps,c.steps);
    assert.equal(result.originalBytes,"not_checked");
  }
});
test("cross-case substitution and altered digests rejected",async()=>{
  for(const a of CASES)for(const b of CASES)if(a!==b){
    const swapped={...fixtureReceipt(a.id),sha256:fixtureReceipt(b.id).sha256};
    for(const surface of ["jira","confluence"])await assert.rejects(verifyStored(fixtureRequest,swapped,surface),/Integrity check failed/);
    const result=compare(fixtureReceipt(a.id),fixtureReceipt(b.id));
    assert.equal(result.referenceMatch,"mismatch");
    assert.deepEqual(result.fixtureChecks,{jira:"match",confluence:"match"});
    assert.ok(result.reviewSteps.some(s=>s.includes("case identity conflict")));
  }
});
test("unknown case and malformed request cannot select arbitrary bytes",()=>{
  assert.equal(fixtureReceipt("constructor"),null);
  const unknown={...fixtureReceipt(CASES[0].id),case_id:"11111111-1111-4111-8111-111111111111"};
  assert.deepEqual(compare(unknown,unknown).fixtureChecks,{jira:"unknown_case",confluence:"unknown_case"});
  assert.equal(fixtureRequest({method:"GET",path:"/forge/cases/"+CASES[0].id+"/receipts\n"}).status,404);
  assert.equal(fixtureRequest({method:"POST",path:"/forge/cases/pilot",text:"private"}).status,400);
});
