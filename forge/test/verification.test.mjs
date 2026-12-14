import test from "node:test";
import assert from "node:assert/strict";
import {invokeEvidenceRemote, lookupReceipts, verifyStored} from "../src/verification.mjs";
import {issueReceipt, verifyLinkedReceipt} from "../src/receipt.mjs";
const receipt = {schema:"fraudshield-receipt-v1",case_id:"12345678-1234-1234-1234-123456789abc",sha256:"a".repeat(64)};
const time = "2026-11-27T10:00:00Z";
test("lookup limits references to the requested case", async () => {
  const result = await lookupReceipts(async () => ({status:200,body:{receipts:[receipt]}}),receipt.case_id);
  assert.deepEqual(result,[receipt]);
  await assert.rejects(lookupReceipts(async () => ({status:200,body:{receipts:[receipt]}}),receipt.case_id.replace("1","2")));
});
test("verify binds success to the exact original and server timestamp", async () => {
  const body = {...receipt, verified:true, checked_at:time};
  assert.equal(await verifyStored(async () => ({status:200,body}),receipt),time);
  const pythonTime = "2026-11-27T10:00:00.123456+00:00";
  assert.equal(await verifyStored(async () => ({
    status:200, body:{...body, checked_at:pythonTime},
  }), receipt), pythonTime);
  for (const change of [{verified:false},{sha256:"b".repeat(64)},{case_id:"other"},{checked_at:"invalid"},{checked_at:"2026-02-30T10:00:00Z"},{checked_at:"2026-11-27"},{checked_at:"2026-11-27T10:00:00"}])
    await assert.rejects(verifyStored(async () => ({status:200,body:{...body,...change}}),receipt));
});
test("denial, mismatch and network failure never display verification", async () => {
  for (const status of [401,403,404,409,503])
    await assert.rejects(verifyStored(async () => ({status}),receipt));
  await assert.rejects(verifyStored(async () => { throw Error("offline"); },receipt));
});

test("connector failures do not expose provider diagnostics to the investigator", async () => {
  const failure = async () => { throw Error("synthetic private provider diagnostic"); };
  const expectMessage = message => error => error.message === message;
  for (const action of [
    () => lookupReceipts(failure, receipt.case_id),
    () => verifyStored(failure, receipt, "confluence"),
    () => invokeEvidenceRemote(failure, {path: "/forge/cases/pilot", method: "POST"}),
  ]) await assert.rejects(action(), expectMessage("Evidence service unavailable. Check access and retry."));
  await assert.rejects(issueReceipt(failure, 1, JSON.stringify(receipt)), expectMessage("Could not save receipt."));
  await assert.rejects(issueReceipt(async () => ({ok: true, json: failure}), 1), expectMessage("Cannot read receipt."));
});
test("Confluence verifies the configured receipt on its dedicated route", async () => {
  const invoke = async ({path, method}) => {
    assert.equal(method, "POST");
    assert.equal(path, "/forge/cases/" + receipt.case_id + "/receipts/" + receipt.sha256 + "/report-verify");
    return {status:200, body:{...receipt, verified:true, checked_at:time}};
  };
  assert.equal(await verifyStored(invoke, receipt, "confluence"), time);
});

test("lookup rejects non-string and oversized identifiers before invoking remote",async()=>{
  let calls=0;
  for(const id of [null,42,{}, " ".repeat(129)]){
    await assert.rejects(lookupReceipts(async()=>{calls++;},id),/UUID/);
  }
  assert.equal(calls,0);
});

test("Jira displays success only if both issue reads match the verified original", async () => {
  for (const after of [receipt, {...receipt, sha256: "b".repeat(64)}, null, "unreadable"]) {
    const states = [receipt, after];
    const request = async () => {
      const value = states.shift();
      if (value === "unreadable") return {ok: false, status: 503};
      if (value === null) return {ok: false, status: 404};
      return {ok: true, json: async () => ({value})};
    };
    const result = verifyLinkedReceipt(request, 1, receipt, async checked => {
      assert.deepEqual(checked, receipt);
      return time;
    });
    if (after === receipt) assert.equal(await result, time);
    else await assert.rejects(result);
    assert.equal(states.length, 0);
  }
});

test("a removed issue reference stops verification before contacting the remote", async () => {
  let calls = 0;
  await assert.rejects(verifyLinkedReceipt(async () => ({ok: false, status: 404}), 1, receipt,
    async () => { calls++; return time; }));
  assert.equal(calls, 0);
});
