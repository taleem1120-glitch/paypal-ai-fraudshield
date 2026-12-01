import test from "node:test";
import assert from "node:assert/strict";
import {issueReceipt, parseReceipt, saveReviewedReceipt} from "../src/receipt.mjs";
const receipt = {schema:"fraudshield-receipt-v1",case_id:"12345678-1234-1234-1234-123456789abc",sha256:"a".repeat(64)};
test("save, retry and read use one issue property", async () => {
  const properties = new Map();
  async function request(url, options) {
    if (options) properties.set(url, JSON.parse(options.body));
    return {ok:true,json:async () => ({value:properties.get(url)})};
  }
  for (let i=0;i<2;i++) await issueReceipt(request, 42, JSON.stringify(receipt));
  assert.equal(properties.size,1);
  assert.deepEqual(await issueReceipt(request,42),receipt);
});
test("forbidden and missing responses", async () => {
  assert.equal(await issueReceipt(async () => ({status:404}),1),null);
  await assert.rejects(issueReceipt(async () => ({status:403}),1,JSON.stringify(receipt)));
});
test("reject whole reports, extra fields, oversized input and invalid IDs", async () => {
  for (const v of [{...receipt, actor:"private"}, {...receipt, sha256:"x"}, {}, null]) {
    assert.throws(() => parseReceipt(JSON.stringify(v)));
  }
  assert.throws(() => parseReceipt(" ".repeat(513)));
  await assert.rejects(issueReceipt(null,"1/other"));
});

test("reviewed linking verifies and confirms the saved receipt", async () => {
  let current = null, writes = 0;
  const request = async (_, options) => {
    if (options) { writes++; current = JSON.parse(options.body); return {ok:true}; }
    return current ? {ok:true,json:async () => ({value:current})} : {status:404};
  };
  const result = await saveReviewedReceipt(request, 42, receipt, null, async () => "verified");
  assert.deepEqual(result, {saved:receipt,time:"verified"});
  assert.equal(writes, 1);
});
test("stale or unreadable reference prevents overwriting", async () => {
  const other = {...receipt,sha256:"b".repeat(64)};
  let writes = 0, verifies = 0;
  const request = async (_, options) => {
    if (options) { writes++; return {ok:true}; }
    return {ok:true,json:async () => ({value:other})};
  };
  await assert.rejects(saveReviewedReceipt(request,42,receipt,null,async () => { verifies++; }), /changed/);
  await assert.rejects(saveReviewedReceipt(async () => ({status:403}),42,receipt,null,async () => { verifies++; }));
  assert.equal(writes,0);
  assert.equal(verifies,0);
});
test("change during verification prevents save", async () => {
  let current = null, writes = 0;
  const request = async (_, options) => {
    if (options) { writes++; return {ok:true}; }
    return current ? {ok:true,json:async () => ({value:current})} : {status:404};
  };
  await assert.rejects(saveReviewedReceipt(request,42,receipt,null,async () => {
    current = {...receipt,sha256:"b".repeat(64)};
    return "verified";
  }), /changed during verification/);
  assert.equal(writes,0);
});
