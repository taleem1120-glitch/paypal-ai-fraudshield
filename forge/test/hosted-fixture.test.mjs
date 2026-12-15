import test from "node:test";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {fixtureRequest,FIXTURE,CASE_ID} from "../src/hosted-fixture.mjs";
import {lookupReceipts,verifyStored} from "../src/verification.mjs";
const ref = fixtureRequest({method:"POST",path:"/forge/cases/pilot"}).body;
test("public fixture uses actual SHA256 of fixed bytes",()=>{
  assert.equal(ref.case_id,CASE_ID);
  assert.equal(ref.sha256,createHash("sha256").update(FIXTURE).digest("hex"));
  assert.equal(JSON.parse(FIXTURE).synthetic,true);
});
test("lookup and both verification surfaces use existing contract",async()=>{
  assert.deepEqual(await lookupReceipts(fixtureRequest,CASE_ID),[ref]);
  for(const surface of ["jira","confluence"])
    assert.ok(await verifyStored(fixtureRequest,ref,surface));
});
test("modified digest rejected on both surfaces",async()=>{
  for(const surface of ["jira","confluence"])
    await assert.rejects(verifyStored(fixtureRequest,{...ref,sha256:"f".repeat(64)},surface),/Integrity check failed/);
});
test("arbitrary case, methods and paths rejected",()=>{
  for(const request of [
    {method:"GET",path:"/forge/cases/11111111-1111-4111-8111-111111111111/receipts"},
    {method:"GET",path:"/forge/cases/pilot"},
    {method:"POST",path:"/cases"},
    {method:"GET",path:"https://example.com"},
    {method:"POST",path:"/forge/cases/pilot?extra=1"}])
    assert.equal(fixtureRequest(request).status,404);
});
test("invalid and excessive input rejected",()=>{
  for(const req of [null,[],{}, {method:"POST",path:"/forge/cases/pilot",body:"private"},
    {method:"POST",path:"x".repeat(181)}, {method:1,path:"/forge/cases/pilot"}])
    assert.equal(fixtureRequest(req).status,400);
});
test("returned receipt mutation does not affect next check",()=>{
  const first=fixtureRequest({method:"POST",path:"/forge/cases/pilot"});
  first.body.sha256="x";
  assert.deepEqual(fixtureRequest({method:"POST",path:"/forge/cases/pilot"}).body,ref);
});
