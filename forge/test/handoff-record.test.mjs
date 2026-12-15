import test from "node:test";
import assert from "node:assert/strict";
import {CASES} from "../src/fixture-data.mjs";
import {fixtureReceipt,fixtureRequest} from "../src/hosted-fixture.mjs";
import {encodeHandoff,parseReportReference} from "../src/handoff-record.mjs";
import {verifyStored} from "../src/verification.mjs";
const ref=fixtureReceipt(CASES[0].id),other=fixtureReceipt(CASES[1].id);
const record={schema:"fraudshield-synthetic-review-v1",receipt:ref,decision:"needs_corroboration",checked_at:"2026-12-15T17:00:00Z"};
const text=encodeHandoff(record,ref);
test("public reviewer handoff round trip retains reference and reported disposition",async()=>{
  const value=parseReportReference(text);
  assert.deepEqual(value,{receipt:ref,reportedDecision:record.decision,reportedCheckedAt:record.checked_at});
  assert.ok(await verifyStored(fixtureRequest,value.receipt,"confluence"));
});
test("receipt-only reports remain compatible",()=>{
  assert.deepEqual(parseReportReference(JSON.stringify(ref)),{receipt:ref,reportedDecision:null,reportedCheckedAt:null});
});
test("stale or missing review cannot be exported",()=>{
  assert.throws(()=>encodeHandoff(record,other),/Current review/);
  assert.throws(()=>encodeHandoff(null,ref),/Current review/);
});
test("ambiguous and unexpected handoff fields refused",()=>{
  for(const value of [text.replace('"decision":','"decision":"ready_for_handoff","decision":'),
    text.replace('"decision":','"decis'+String.raw`\u0069`+'on":"ready_for_handoff","decision":'),
    text.replace('"decision":','"verified":true,"decision":'),
    text.replace("needs_corroboration","fraud_confirmed"),text.replace(record.checked_at,"invalid"),
    text.replace(ref.case_id,"11111111-1111-4111-8111-111111111111")," ".repeat(769)])
    assert.throws(()=>parseReportReference(value),/Invalid|Unknown/);
});
test("syntactically valid tampered handoff cannot pass fresh verification",async()=>{
  const parsed=parseReportReference(text.replace(ref.sha256,"0".repeat(64)));
  assert.equal(parsed.reportedDecision,record.decision);
  await assert.rejects(verifyStored(fixtureRequest,parsed.receipt,"confluence"),/Integrity check failed/);
});
