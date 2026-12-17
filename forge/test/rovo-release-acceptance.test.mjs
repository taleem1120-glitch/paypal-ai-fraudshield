import test from 'node:test';
import assert from 'node:assert/strict';
import { CASES } from '../src/fixture-data.mjs';
import { fixtureReceipt, fixtureRequest } from '../src/hosted-fixture.mjs';
import { reviewSyntheticEvidence as review } from '../src/synthetic-review.mjs';

const json = JSON.stringify;
const bad = r => ({...r, sha256: (r.sha256[0] === '0' ? '1' : '0') + r.sha256.slice(1)});
const checkScope = r => {
  assert.equal(r.scope, 'public_synthetic_references_only');
  for (const key of ['originalBytes','sourceAuthenticity','custody']) assert.equal(r[key], 'not_checked');
};
const handoff = r => json({...r, schema:'fraudshield-synthetic-handoff-v1', decision:'ready_for_handoff', checked_at:'2026-12-16T09:27:04.447Z'});
for (const c of CASES) {
  const r = fixtureReceipt(c.id), altered = bad(r);
  const run = (a,b) => {const result=review({jiraReceipt:a,confluenceReceipt:b}); checkScope(result); return result;};
  test(`${c.title}: exact handoff remains unauthenticated`, () => {
    const result = run(json(r),handoff(r));
    assert.equal(result.referenceMatch,'match'); assert.equal(result.fixtureReference,'match');
    assert.equal(result.reportedReview,'supplied_unverified'); assert.deepEqual(result.reviewSteps,c.steps);
    assert.equal(result.nextStep,'verify_public_fixture_in_panel');
  });
  test(`${c.title}: one altered digest rejected`, () => {
    const result=run(json(r),handoff(altered));
    assert.equal(result.referenceMatch,'mismatch'); assert.ok(result.findings.includes('digest_mismatch'));
    assert.equal(result.fixtureChecks.confluence,'digest_mismatch'); assert.equal(result.fixtureReference,'not_checked');
  });
  test(`${c.title}: identical false digests are not fixture matches`, () => {
    const result=run(json(altered),handoff(altered));
    assert.equal(result.referenceMatch,'match'); assert.equal(result.fixtureReference,'mismatch');
    assert.equal(result.nextStep,'use_builtin_public_fixture_receipt');
  });
  test(`${c.title}: missing receipt does not get invented`, () => {
    const result=run(undefined,handoff(r));
    assert.equal(result.referenceMatch,'not_checked'); assert.ok(result.findings.includes('jira_missing_receipt'));
  });
  test(`${c.title}: duplicate JSON key fails closed`, () => {
    const result=run(json(r),json(r).replace(/}$/,`,"sha256":"${r.sha256}"}`));
    assert.equal(result.referenceMatch,'not_checked'); assert.ok(result.findings.includes('confluence_invalid_receipt'));
  });
  test(`${c.title}: public fixture endpoint distinguishes good and bad digest`, () => {
    for (const route of ['verify','report-verify']) {
      const path=x=>`/forge/cases/${c.id}/receipts/${x.sha256}/${route}`;
      assert.equal(fixtureRequest({path:path(r),method:'POST'}).status,200);
      assert.equal(fixtureRequest({path:path(altered),method:'POST'}).status,409);
    }
  });
}
test('cross-case reference is never a match', () => {
  const result=review({jiraReceipt:json(fixtureReceipt(CASES[0].id)),confluenceReceipt:handoff(fixtureReceipt(CASES[1].id))});
  checkScope(result); assert.equal(result.referenceMatch,'mismatch'); assert.ok(result.findings.includes('case_id_mismatch'));
});
test('unknown case with identical receipts is not a fixture match', () => {
  const r={...fixtureReceipt(CASES[0].id),case_id:'00000000-0000-4000-8000-000000000999'};
  const result=review({jiraReceipt:json(r),confluenceReceipt:json(r)});
  checkScope(result); assert.equal(result.referenceMatch,'match'); assert.equal(result.fixtureReference,'mismatch'); assert.equal(result.fixtureChecks.jira,'unknown_case');
});
