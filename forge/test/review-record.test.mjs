import test from "node:test";
import assert from "node:assert/strict";
import {CASES} from "../src/fixture-data.mjs";
import {fixtureReceipt,fixtureRequest} from "../src/hosted-fixture.mjs";
import {readReview,saveReview,reviewState} from "../src/review-record.mjs";
const ref=fixtureReceipt(CASES[0].id),other=fixtureReceipt(CASES[1].id);
const receiptPath="/rest/api/3/issue/123/properties/fraudshield.synthetic.receipt.v1";
const reviewPath="/rest/api/3/issue/123/properties/fraudshield.synthetic.review.v1";
function store(){
  const values=new Map([[receiptPath,ref]]);
  let deny=false, writes=0;
  const request=async(path,options)=>{
    assert.ok([receiptPath,reviewPath].includes(path));
    if(options?.method==="PUT"){
      if(deny)return {ok:false,status:403};
      values.set(path,JSON.parse(options.body));writes++;
      return {ok:true,status:200};
    }
    return values.has(path)?{ok:true,status:200,json:async()=>({value:structuredClone(values.get(path))})}:{ok:false,status:404};
  };
  return {request,values,deny:()=>{deny=true;},writes:()=>writes};
}
test("save and reload review linked to verified public receipt",async()=>{
  const s=store();
  assert.equal(await readReview(s.request,123),null);
  const record=await saveReview(s.request,123,ref,"ready_for_handoff",null,fixtureRequest);
  assert.deepEqual(await readReview(s.request,123),record);
  assert.equal(reviewState(record,ref),"current_reference");
  assert.equal(reviewState(record,other),"stale_reference");
  assert.equal(s.writes(),1);
});
test("stale reference cannot be saved",async()=>{
  const s=store();s.values.set(receiptPath,other);
  await assert.rejects(saveReview(s.request,123,ref,"escalate_review",null,fixtureRequest),/reference changed/);
  assert.equal(s.writes(),0);
});
test("altered digest cannot produce review even if linked",async()=>{
  const s=store(),bad={...ref,sha256:"0".repeat(64)};s.values.set(receiptPath,bad);
  await assert.rejects(saveReview(s.request,123,bad,"escalate_review",null,fixtureRequest),/Integrity check failed/);
  assert.equal(s.writes(),0);
});
test("changed prior review is not overwritten",async()=>{
  const s=store();
  await saveReview(s.request,123,ref,"needs_corroboration",null,fixtureRequest);
  await assert.rejects(saveReview(s.request,123,ref,"ready_for_handoff",null,fixtureRequest),/Saved review changed/);
  assert.equal(s.writes(),1);
});
test("write denial does not claim a saved review",async()=>{
  const s=store();s.deny();
  await assert.rejects(saveReview(s.request,123,ref,"escalate_review",null,fixtureRequest),/Cannot save review/);
  assert.equal(await readReview(s.request,123),null);
});
test("reference changed during verification prevents write",async()=>{
  const s=store();
  await assert.rejects(saveReview(s.request,123,ref,"escalate_review",null,request=>{
    s.values.set(receiptPath,other);return fixtureRequest(request);
  }),/reference changed/);
  assert.equal(s.writes(),0);
});
test("unrecognized decisions, IDs and malformed saved records are rejected",async()=>{
  const s=store();
  await assert.rejects(saveReview(s.request,123,ref,"fraud_confirmed",null,fixtureRequest),/Invalid review decision/);
  await assert.rejects(readReview(s.request,"123/other"),/Issue unavailable/);
  s.values.set(reviewPath,{schema:"fraudshield-synthetic-review-v1",receipt:ref,decision:"ready_for_handoff",checked_at:"not a time"});
  await assert.rejects(readReview(s.request,123),/Invalid saved review/);
  assert.equal(s.writes(),0);
});

test("review read transport errors never expose private diagnostics",async()=>{
  await assert.rejects(readReview(async()=>{throw Error("synthetic private provider diagnostic");},123),
    error=>error.message==="Cannot read saved review.");
});
test("review JSON decoding errors never expose provider response contents",async()=>{
  await assert.rejects(readReview(async()=>({ok:true,status:200,json:async()=>{throw Error("synthetic private response content");}}),123),
    error=>error.message==="Cannot read saved review.");
});
test("uncertain review write must not disclose diagnostics or claim that no write occurred",async()=>{
  const s=store();
  const request=async(path,options)=>{
    const result=await s.request(path,options);
    if(path===reviewPath&&options?.method==="PUT")throw Error("synthetic private provider diagnostic");
    return result;
  };
  await assert.rejects(saveReview(request,123,ref,"ready_for_handoff",null,fixtureRequest),
    error=>error.message==="Cannot confirm review save. Refresh before retrying.");
  assert.equal(s.writes(),1);
  assert.equal((await readReview(s.request,123)).decision,"ready_for_handoff");
});
