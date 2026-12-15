const fs=require("node:fs");
const path=require("node:path");
const assert=require("node:assert/strict");
const root=process.argv[2];
assert.ok(root);
const packages=["css-what","css-select","cheerio","cheerio-select","@forge/manifest"];
const expectedOutputs=[["hosted-ui-meta.json",["issue.js","report.js"]],["hosted-functions-meta.json",["hosted-resolver.js","rovo-review.js"]]];
for(const [filename,expected] of expectedOutputs){
  const metadata=JSON.parse(fs.readFileSync(path.join(root,filename),"utf8"));
  const outputs=Object.entries(metadata.outputs||{});
  assert.deepEqual(outputs.map(([name])=>path.basename(name)).sort(),expected.sort());
  const footprint=Object.fromEntries(packages.map(pkg=>[pkg,0]));
  for(const [,out] of outputs){
    assert.ok(out.bytes>0 && out.inputs && Object.keys(out.inputs).length);
    for(const [input,detail] of Object.entries(out.inputs)){
      assert.ok(Number.isSafeInteger(detail.bytesInOutput)&&detail.bytesInOutput>=0);
      const normalized="/"+input.replace(/\\/g,"/");
      for(const pkg of packages)if(normalized.includes("/node_modules/"+pkg+"/"))footprint[pkg]+=detail.bytesInOutput;
    }
    // A separately installed external dependency would escape the bundle footprint.
    for(const imported of out.imports||[]){
      if(imported.external)for(const pkg of packages)
        assert.ok(imported.path!==pkg&&!imported.path.startsWith(pkg+"/"),"Unexpected external flagged dependency");
    }
  }
  console.log(JSON.stringify({file:filename,matchedPackageBytes:footprint}));
  assert.ok(Object.values(footprint).every(n=>n===0),"Flagged package code included in offline bundle");
}
const action=require(path.join(root,"hosted-functions","rovo-review.js"));
const resolver=require(path.join(root,"hosted-functions","hosted-resolver.js"));
assert.equal(typeof resolver.handler,"function");
assert.equal(typeof action.reviewEvidence,"function");
const receipt={schema:"fraudshield-receipt-v1",case_id:"00000000-0000-4000-8000-000000000001",sha256:"f2b234f3691d74850c53c756370f64dc341098647b7b25705fdae2f49b158ba3"};
function check(ref){const s=JSON.stringify(ref);return action.reviewEvidence({jiraReceipt:s,confluenceReceipt:s});}
const match=check(receipt);
assert.equal(match.fixtureReference,"match");
assert.equal(match.originalBytes,"not_checked");
assert.equal(check({...receipt,sha256:"0".repeat(64)}).fixtureReference,"mismatch");
console.log("PASS: packaged synthetic action known-answer and non-fixture checks; resolver export exists. No live Forge invocation.");
