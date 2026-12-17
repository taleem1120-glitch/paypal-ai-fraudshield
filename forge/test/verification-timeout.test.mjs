import test from 'node:test';
import assert from 'node:assert/strict';
import {invokeEvidenceRemote} from '../src/verification.mjs';

const request = {path:'/forge/cases/pilot',method:'POST'};
const unavailable = /Evidence service unavailable/;
const delay = ms => new Promise(resolve => setTimeout(resolve,ms));

test('late successful responses cannot turn a timed-out operation into success', async()=>{
  let calls=0;
  await assert.rejects(invokeEvidenceRemote(async input=>{
    assert.equal(input,request); calls++; await delay(30); return {status:200};
  },request,5),unavailable);
  await delay(35);
  assert.equal(calls,1);
});
test('late rejection is consumed and diagnostics do not escape',async()=>{
  await assert.rejects(invokeEvidenceRemote(async()=>{
    await delay(30); throw Error('private provider diagnostic');
  },request,5),unavailable);
  await delay(35);
});
test('successful immediate and asynchronous responses retain their identity',async()=>{
  const response={status:200};
  assert.equal(await invokeEvidenceRemote(()=>response,request,50),response);
  assert.equal(await invokeEvidenceRemote(async()=>response,request,50),response);
});
test('synchronous failure retains the safe error contract',async()=>{
  await assert.rejects(invokeEvidenceRemote(()=>{throw Error('private');},request,50),unavailable);
});
test('invalid deadlines fail before invocation',async()=>{
  let calls=0;
  for(const ms of [0,-1,NaN,Infinity,1.5,'5',60001,null])
    await assert.rejects(invokeEvidenceRemote(()=>{calls++;return {};},request,ms),/Invalid evidence request timeout/);
  assert.equal(calls,0);
});
