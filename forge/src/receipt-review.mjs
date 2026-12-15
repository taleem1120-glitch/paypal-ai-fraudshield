import {parseReceipt} from './receipt.mjs';

// Only compares supplied references. No storage, network, identity or evidence access.
export function reviewEvidence(payload) {
  function inspect(value) {
    if (value === undefined || value === null || value === '') return {state:'missing'};
    try {return {state:'valid', receipt:parseReceipt(value)};}
    catch {return {state:'invalid'};}
  }
  const jira = inspect(payload?.jiraReceipt);
  const report = inspect(payload?.confluenceReceipt);
  const findings = [];
  for (const [surface, item] of [['jira', jira], ['confluence', report]]) {
    if (item.state !== 'valid') findings.push(surface + '_' + item.state + '_receipt');
  }
  let referenceMatch = 'not_checked';
  if (jira.state === 'valid' && report.state === 'valid') {
    if (jira.receipt.case_id !== report.receipt.case_id) findings.push('case_id_mismatch');
    if (jira.receipt.sha256 !== report.receipt.sha256) findings.push('digest_mismatch');
    referenceMatch = findings.length ? 'mismatch' : 'match';
  }
  return {referenceMatch, findings, originalBytes: 'not_checked', sourceAuthenticity: 'not_checked',
    custody: 'not_checked', nextStep: referenceMatch === 'match' ? 'verify_original_in_authorized_panel' : 'review_references_before_linking'};
}
