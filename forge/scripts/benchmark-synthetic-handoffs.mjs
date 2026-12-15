// Controlled reference-check benchmark, not a human or commercial-product comparison.
import assert from "node:assert/strict";
import {performance} from "node:perf_hooks";
import {CASES} from "../src/fixture-data.mjs";
import {fixtureReceipt} from "../src/hosted-fixture.mjs";
import {reviewEvidence} from "../src/receipt-review.mjs";
import {reviewSyntheticEvidence} from "../src/synthetic-review.mjs";

const golden=[
  "f2b234f3691d74850c53c756370f64dc341098647b7b25705fdae2f49b158ba3",
  "661fb7c8b43047472779f24a3f32ef383409d0ae9d6ea53283f105ea71d60931",
  "ac158bbf374e066e9d01de755088e818ce1777567c544f9c1b72f9f0b80f048b"
];
const refs=CASES.map((c,i)=>{
  const ref=fixtureReceipt(c.id);
  assert.equal(ref.sha256,golden[i]);
  return ref;
});
const pairs=[];
function add(label,a,b,expected){pairs.push({label,payload:{jiraReceipt:a,confluenceReceipt:b},expected});}
for(const ref of refs){
  const good=JSON.stringify(ref);
  const wrong=JSON.stringify({...ref,sha256:"0".repeat(64)});
  const unknown=JSON.stringify({...ref,case_id:"11111111-1111-4111-8111-111111111111"});
  add("correct_pair",good,good,true);
  add("identical_wrong_digest",wrong,wrong,false);
  add("identical_unknown_case",unknown,unknown,false);
  add("changed_digest",good,wrong,false);
  add("missing",good,undefined,false);
  add("malformed",good,'{"schema":null,'+good.slice(1),false);
}
for(const a of refs)for(const b of refs)if(a!==b)add("cross_case",JSON.stringify(a),JSON.stringify(b),false);
assert.equal(pairs.length,24);
const baseline=p=>reviewEvidence(p).referenceMatch==="match";
const enhanced=p=>{const result=reviewSyntheticEvidence(p);return result.referenceMatch==="match"&&result.fixtureReference==="match";};
function confusion(fn){
  const result={tp:0,tn:0,fp:0,fn:0};
  for(const row of pairs){
    const actual=fn(row.payload);
    result[row.expected?(actual?"tp":"fn"):(actual?"fp":"tn")]++;
  }
  return result;
}
function timing(fn){
  for(let i=0;i<20;i++)for(const row of pairs)fn(row.payload);
  const samples=[];
  for(let i=0;i<100;i++)for(const row of pairs){
    const start=performance.now();fn(row.payload);samples.push(performance.now()-start);
  }
  samples.sort((a,b)=>a-b);
  return {operations:samples.length,p50_ms:samples[Math.floor((samples.length-1)*0.5)],
    p95_ms:samples[Math.floor((samples.length-1)*0.95)]};
}
const referenceOnly=confusion(baseline),caseAware=confusion(enhanced);
assert.deepEqual(referenceOnly,{tp:3,tn:15,fp:6,fn:0});
assert.deepEqual(caseAware,{tp:3,tn:21,fp:0,fn:0});
console.log(JSON.stringify({scope:"authored deterministic public fixture reference pairs; no human performance, real fraud or competitor accuracy claim",
  cases:pairs.length,referenceOnly,caseAware,referenceOnlyTiming:timing(baseline),caseAwareTiming:timing(enhanced)},null,2));
