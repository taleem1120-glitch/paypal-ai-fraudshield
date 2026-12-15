import test from 'node:test';
import assert from 'node:assert/strict';
import {reviewEvidence} from '../src/receipt-review.mjs';
const receipt = {schema:'fraudshield-receipt-v1',case_id:'12345678-1234-1234-1234-123456789abc',sha256:'a'.repeat(64)};
const text = JSON.stringify(receipt);
const pair = (a,b) => reviewEvidence({jiraReceipt:a,confluenceReceipt:b});
test('equal references never assert original verification',()=>{
  const r=pair(text,text);
  assert.deepEqual(r,{referenceMatch:'match',findings:[],originalBytes:'not_checked',sourceAuthenticity:'not_checked',custody:'not_checked',nextStep:'verify_original_in_authorized_panel'});
});
test('different digests and case IDs are independently reported',()=>{
  assert.deepEqual(pair(text,JSON.stringify({...receipt,sha256:'b'.repeat(64)})).findings,['digest_mismatch']);
  assert.deepEqual(pair(text,JSON.stringify({...receipt,case_id:'22345678-1234-1234-1234-123456789abc',sha256:'b'.repeat(64)})).findings,['case_id_mismatch','digest_mismatch']);
});
test('missing and malformed inputs do not become matches',()=>{
  assert.deepEqual(pair(undefined,'bad').findings,['jira_missing_receipt','confluence_invalid_receipt']);
  assert.equal(reviewEvidence(null).referenceMatch,'not_checked');
});
test('duplicate names remain invalid',()=>{
  assert.equal(pair(text,'{"schema":null,'+text.slice(1)).referenceMatch,'not_checked');
});
test('whitespace and field order do not change meaning',()=>{
  assert.equal(pair(text,JSON.stringify({sha256:receipt.sha256,case_id:receipt.case_id,schema:receipt.schema},null,2)).referenceMatch,'match');
});
test('outputs do not disclose input content or trust invented verification flags',()=>{
  const result=reviewEvidence({jiraReceipt:'synthetic-private-content',confluenceReceipt:text,verified:true,custody:'verified'});
  const encoded=JSON.stringify(result);
  assert.equal(result.originalBytes,'not_checked');
  assert.equal(result.custody,'not_checked');
  assert.ok(!encoded.includes('synthetic-private-content'));
  assert.ok(!encoded.includes(receipt.sha256));
  assert.ok(!encoded.includes(receipt.case_id));
});
