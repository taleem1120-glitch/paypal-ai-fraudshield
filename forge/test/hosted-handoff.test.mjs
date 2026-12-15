import test from "node:test";
import assert from "node:assert/strict";
import {fixtureRequest,FIXTURE,CASE_ID} from "../src/hosted-fixture.mjs";
import {syntheticJiraRequest} from "../src/synthetic-jira.mjs";
import {issueReceipt,saveReviewedReceipt,verifyLinkedReceipt} from "../src/receipt.mjs";
import {verifyStored} from "../src/verification.mjs";
import {reviewEvidence} from "../src/receipt-review.mjs";

const ref=fixtureRequest({method:"POST",path:"/forge/cases/pilot"}).body;
const expected="f2b234f3691d74850c53c756370f64dc341098647b7b25705fdae2f49b158ba3";
const property="/rest/api/3/issue/123/properties/fraudshield.synthetic.receipt.v1";
function simulatedJira(canWrite=true) {
  let saved=null, writes=0;
  const request=syntheticJiraRequest(async(path,options)=>{
    assert.equal(path,property);
    if(options?.method==="PUT"){
      if(!canWrite)return {ok:false,status:403};
      saved=JSON.parse(options.body);writes++;
      return {ok:true,status:200};
    }
    return saved ? {ok:true,status:200,json:async()=>({value:saved})} : {ok:false,status:404};
  });
  return {request,writes:()=>writes};
}
test("fixture known-answer digest agrees with independent sha256sum and length",()=>{
  assert.equal(Buffer.byteLength(FIXTURE,"utf8"),103);
  assert.equal(ref.sha256,expected);
  assert.equal(ref.case_id,CASE_ID);
});
test("synthetic namespace refuses unexpected paths",()=>{
  const request=syntheticJiraRequest(()=>{assert.fail("must not call Jira");});
  for(const path of ["/rest/api/3/issue/123/properties/other","/rest/api/3/issue/abc/properties/fraudshield.receipt.v1",null])
    assert.throws(()=>request(path),/Unexpected synthetic/);
});
test("complete mocked Jira handoff then real fixture check and Rovo comparison",async()=>{
  const jira=simulatedJira();
  assert.equal(await issueReceipt(jira.request,123),null);
  const result=await saveReviewedReceipt(jira.request,123,ref,null,r=>verifyStored(fixtureRequest,r));
  assert.equal(jira.writes(),1);
  assert.deepEqual(result.saved,ref);
  assert.ok(await verifyLinkedReceipt(jira.request,123,result.saved,r=>verifyStored(fixtureRequest,r)));
  const confluence=JSON.parse(JSON.stringify(result.saved));
  assert.ok(await verifyStored(fixtureRequest,confluence,"confluence"));
  const review=reviewEvidence({jiraReceipt:JSON.stringify(ref),confluenceReceipt:JSON.stringify(confluence)});
  assert.equal(review.referenceMatch,"match");
  assert.equal(review.originalBytes,"not_checked");
});
test("tampered reference cannot be linked and Confluence rejects it",async()=>{
  const jira=simulatedJira();
  const altered={...ref,sha256:"0".repeat(64)};
  await assert.rejects(saveReviewedReceipt(jira.request,123,altered,null,r=>verifyStored(fixtureRequest,r)),/Integrity check failed/);
  assert.equal(jira.writes(),0);
  await assert.rejects(verifyStored(fixtureRequest,altered,"confluence"),/Integrity check failed/);
  assert.equal(reviewEvidence({jiraReceipt:JSON.stringify(ref),confluenceReceipt:JSON.stringify(altered)}).referenceMatch,"mismatch");
});
test("mocked Jira write denial prevents linking even after public fixture check",async()=>{
  const jira=simulatedJira(false);
  await assert.rejects(saveReviewedReceipt(jira.request,123,ref,null,r=>verifyStored(fixtureRequest,r)),/Could not save receipt/);
  assert.equal(jira.writes(),0);
});
