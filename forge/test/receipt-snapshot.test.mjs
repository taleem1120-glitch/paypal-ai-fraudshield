import test from 'node:test';
import assert from 'node:assert/strict';
import {saveReviewedReceipt, verifyLinkedReceipt} from '../src/receipt.mjs';

const original = {schema:'fraudshield-receipt-v1',case_id:'12345678-1234-1234-1234-123456789abc',sha256:'a'.repeat(64)};
const replacement = {...original,sha256:'b'.repeat(64)};
const time = '2026-12-15T12:00:00Z';
function jira(initial, onRead=()=>{}) {
  let current = initial, writes = 0, reads = 0;
  return {get writes(){return writes;},get current(){return current;},set current(value){current=value;},
    request:async (_, options)=>{
      if(options){writes++; current=JSON.parse(options.body); return {ok:true};}
      onRead(++reads);
      const snapshot=current;
      return snapshot ? {ok:true,json:async()=>({value:snapshot})}:{status:404};
    }};
}

test('a mutable expected receipt cannot authorize replacement during the first read', async()=>{
  const expected={...original};
  const j=jira(replacement,()=>{expected.sha256=replacement.sha256;});
  let verifies=0;
  await assert.rejects(saveReviewedReceipt(j.request,42,original,expected,async()=>{verifies++;return time;}),/changed/);
  assert.equal(verifies,0); assert.equal(j.writes,0);
});

test('verification callback cannot substitute the reviewed receipt before save',async()=>{
  const j=jira(null);
  await assert.rejects(saveReviewedReceipt(j.request,42,original,null,async candidate=>{candidate.sha256=replacement.sha256;return time;}));
  assert.equal(j.writes,0);
});

test('verification callback cannot mutate the reference compared after verification',async()=>{
  const j=jira(original);
  await assert.rejects(verifyLinkedReceipt(j.request,42,original,async current=>{j.current=replacement;current.sha256=replacement.sha256;return time;}));
});

test('expected snapshot is also fixed during linked verification',async()=>{
  const expected={...original};
  const j=jira(replacement,()=>{expected.sha256=replacement.sha256;});
  let verifies=0;
  await assert.rejects(verifyLinkedReceipt(j.request,42,expected,async()=>{verifies++;return time;}),/changed/);
  assert.equal(verifies,0);
});

test('ordinary verification and linkage still work',async()=>{
  const j=jira(null);
  assert.deepEqual(await saveReviewedReceipt(j.request,42,original,null,async()=>time),{saved:original,time});
  assert.equal(await verifyLinkedReceipt(j.request,42,original,async()=>time),time);
  assert.equal(j.writes,1);
});
