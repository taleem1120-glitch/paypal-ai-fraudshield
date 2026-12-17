import test from 'node:test';
import assert from 'node:assert/strict';
import {syntheticJiraRequest} from '../src/synthetic-jira.mjs';
import {CASES,findCase} from '../src/fixture-data.mjs';
import {fixtureReceipt,fixtureRequest} from '../src/hosted-fixture.mjs';
import {readReview,saveReview,reviewState} from '../src/review-record.mjs';

const path='/rest/api/3/issue/123/properties/fraudshield.receipt.v1';
const mapped='/rest/api/3/issue/123/properties/fraudshield.synthetic.receipt.v1';
const reviewPath='/rest/api/3/issue/123/properties/fraudshield.synthetic.review.v1';
const ref=fixtureReceipt(CASES[0].id), other=fixtureReceipt(CASES[1].id);
const record={schema:'fraudshield-synthetic-review-v1',receipt:ref,decision:'ready_for_handoff',checked_at:'2026-12-17T12:00:00Z'};

test('synthetic Jira adapter allows only GET and validated receipt PUT',()=>{
  const calls=[];
  const request=syntheticJiraRequest((...args)=>{calls.push(args);return 'ok';});
  assert.equal(request(path),'ok');
  assert.equal(request(path,{method:'GET'}),'ok');
  assert.equal(request(path,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(ref)}),'ok');
  assert.equal(calls.length,3);
  assert.ok(calls.every(([url])=>url===mapped));
});
test('forbidden Jira methods and read bodies are rejected before I/O',()=>{
  let calls=0;
  const request=syntheticJiraRequest(()=>{calls++;});
  for(const options of [null,[],{}, {method:'DELETE'},{method:'PATCH'}, {method:'POST'}, {method:'get'}, {method:'GET',body:'private'}])
    assert.throws(()=>request(path,options),/Unexpected synthetic Jira request/);
  assert.equal(calls,0);
});
test('malformed or extended write bodies are rejected before I/O',()=>{
  let calls=0;
  const request=syntheticJiraRequest(()=>{calls++;});
  for(const body of [undefined,{},'bad',JSON.stringify({...ref,extra:'private'})])
    assert.throws(()=>request(path,{method:'PUT',body}),/Invalid receipt/);
  assert.equal(calls,0);
});
test('non-string public case IDs and unsupported methods remain unavailable',()=>{
  for(const value of [null,42,{},[ref.case_id]])assert.equal(findCase(value),null);
  assert.equal(fixtureRequest({method:'DELETE',path:'/forge/cases/'+ref.case_id+'/receipts'}).status,404);
});
test('invalid stored reviews and unauthorized reads cannot become current',async()=>{
  assert.equal(reviewState(null,ref),'missing');
  assert.equal(reviewState(record,null),'stale_reference');
  await assert.rejects(readReview(async()=>({status:403,ok:false}),123),/Cannot read saved review/);
  for(const value of [null,[],42,{}, {...record,schema:'other'}, {...record,decision:'unknown'}, {...record,receipt:{...ref,case_id:'11111111-1111-4111-8111-111111111111'}}])
    await assert.rejects(readReview(async()=>({ok:true,json:async()=>({value})}),123),/Invalid saved review|Unknown public case/);
  for(const id of [null,{},1.5,-1,'1'.repeat(21)])
    await assert.rejects(readReview(()=>assert.fail('must not access Jira'),id),/Issue unavailable/);
});
test('a changed review during verification prevents a write',async()=>{
  let saved=null,writes=0;
  const request=async(url,options)=>{
    if(options){writes++;return {ok:true};}
    const value=url===mapped?ref:saved;
    return value?{ok:true,json:async()=>({value})}:{status:404};
  };
  await assert.rejects(saveReview(request,123,ref,'ready_for_handoff',null,r=>{saved=record;return fixtureRequest(r);}),/Saved review changed/);
  assert.equal(writes,0);
});
test('a changed reference after a write cannot be reported as success',async()=>{
  let saved=null,linked=ref,writes=0;
  const request=async(url,options)=>{
    if(options){assert.equal(url,reviewPath);writes++;saved=JSON.parse(options.body);linked=other;return {ok:true};}
    const value=url===mapped?linked:saved;
    return value?{ok:true,json:async()=>({value})}:{status:404};
  };
  await assert.rejects(saveReview(request,123,ref,'ready_for_handoff',null,fixtureRequest),/Saved review or reference changed/);
  assert.equal(writes,1);
});
