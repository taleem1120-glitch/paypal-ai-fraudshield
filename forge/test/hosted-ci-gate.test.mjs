import test from "node:test";
import assert from "node:assert/strict";
import {checkHostedCi} from "../scripts/check-hosted-ci.mjs";
const revision="a".repeat(40);
const branch="engineering/codegeist-hosted-demo";
const repo={full_name:"taleem1120-glitch/paypal-ai-fraudshield"};
const run={head_sha:revision,head_branch:branch,event:"push",path:".github/workflows/codegeist-hosted-demo.yml",
  repository:repo,head_repository:repo,id:123,run_attempt:1,status:"completed",conclusion:"success"};
const check=(runs=[run],changes={})=>checkHostedCi({revision,expectedRevision:revision,branch,dirty:false,pages:[{workflow_runs:runs}],...changes});
test("exact successful hosted CI, no live or cost assertion",()=>{
  const r=check();
  assert.equal(r.runId,123);assert.equal(r.scope,"offline_ci_only");
  assert.equal(r.liveDeployment,"not_checked");assert.equal(r.billing,"not_checked");
});
test("wrong SHA, dirty checkout and wrong branch refused",()=>{
  for(const changes of [{expectedRevision:"b".repeat(40)},{dirty:true},{branch:"main"}])
    assert.throws(()=>check([run],changes),/required/i);
});
test("old success cannot mask pending, failed, or cancelled newer run",()=>{
  for(const change of [{status:"in_progress",conclusion:null},{conclusion:"failure"},{conclusion:"cancelled"}])
    assert.throws(()=>check([run,{...run,id:124,...change}]),/has not succeeded/);
});
test("a newer attempt of same run takes precedence",()=>{
  assert.throws(()=>check([run,{...run,run_attempt:2,status:"in_progress",conclusion:null}]),/has not succeeded/);
});
test("other branch, commit or event does not authorize",()=>{
  for(const change of [{head_sha:"b".repeat(40)},{head_branch:"main"},{event:"workflow_dispatch"}])
    assert.throws(()=>check([{...run,...change}]),/No matching/);
});
test("wrong workflow or repository and malformed identifiers refused",()=>{
  for(const change of [{path:".github/workflows/tests.yml"},{repository:{full_name:"other/repo"}},
      {head_repository:{full_name:"other/repo"}},{id:0},{run_attempt:"1"}])
    assert.throws(()=>check([{...run,...change}]),/identity/);
});
test("ambiguous, absent or malformed pages refused",()=>{
  assert.throws(()=>check([run,run]),/Ambiguous/);
  assert.throws(()=>check([]),/No matching/);
  assert.throws(()=>check([run],{pages:[]}),/Missing/);
  assert.throws(()=>check([run],{pages:[{}]}),/Malformed/);
});
test("pagination includes latest matching result",()=>{
  const r=check([],{pages:[{workflow_runs:[run]},{workflow_runs:[{...run,id:124}]}]});
  assert.equal(r.runId,124);
});

const integrated="engineering/codegeist-integrated-security-rovo-20261217";
const judge="engineering/codegeist-judge-handoff-20261216";
for (const approved of [integrated,judge]) {
  test(`accept exact CI on ${approved}`,()=>{
    const result=check([{...run,head_branch:approved}],{branch:approved});
    assert.equal(result.branch,approved);
    assert.equal(result.judgeInstallation,"not_checked");
  });
}
test("a passing result from another approved branch cannot authorize the integrated candidate",()=>{
  assert.throws(()=>check([run,{...run,head_branch:judge}],{branch:integrated}),/No matching/);
});
test("integrated candidate rejects a newer failed run despite a passing other branch",()=>{
  assert.throws(()=>check([run,{...run,head_branch:integrated,id:124,conclusion:"failure"}],{branch:integrated}),/has not succeeded/);
});
test("unlisted engineering branches and dirty integrated candidates stay blocked",()=>{
  assert.throws(()=>check([{...run,head_branch:integrated+"-copy"}],{branch:integrated+"-copy"}),/required/i);
  assert.throws(()=>check([{...run,head_branch:integrated}],{branch:integrated,dirty:true}),/required/i);
});
