import test from 'node:test';
import assert from 'node:assert/strict';
import { parseReceipt, issueReceipt } from '../src/receipt.mjs';

const receipt = {schema:'fraudshield-receipt-v1', case_id:'12345678-1234-1234-1234-123456789abc', sha256:'a'.repeat(64)};
const raw = JSON.stringify(receipt);

test('rejects duplicate receipt fields, including escaped names', () => {
  for (const prefix of ['"sha256":"'+ 'b'.repeat(64) +'",', '"sha\\u003256":"'+ 'b'.repeat(64) +'",', '"case_id":null,', '"schema":{},']) {
    assert.throws(() => parseReceipt('{' + prefix + raw.slice(1)), /Invalid receipt/);
  }
});

test('retains legal JSON spacing, field order and escaped key spelling', () => {
  assert.deepEqual(parseReceipt(JSON.stringify({sha256:receipt.sha256,schema:receipt.schema,case_id:receipt.case_id},null,2)),receipt);
  assert.deepEqual(parseReceipt(raw.replace('"sha256"','"sha\\u003256"')),receipt);
});

test('rejects nonprimitive or unsafe numeric issue identifiers before I/O', async () => {
  let calls=0;
  const request=async()=>{calls++;return {status:404};};
  for (const id of [{toString(){return '42';}}, ['42'], 9007199254740992, 1.5]) {
    await assert.rejects(issueReceipt(request,id), /Issue unavailable/);
  }
  assert.equal(calls,0);
});

test('supports safe numeric and large exact string identifiers', async () => {
  const paths=[];
  const request=async path=>{paths.push(path);return {status:404};};
  await issueReceipt(request,42);
  await issueReceipt(request,'9007199254740993');
  assert.deepEqual(paths,['/rest/api/3/issue/42/properties/fraudshield.receipt.v1','/rest/api/3/issue/9007199254740993/properties/fraudshield.receipt.v1']);
});
