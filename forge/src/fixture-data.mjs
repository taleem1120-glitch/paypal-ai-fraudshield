// Public fictional cases only. UTF-8 text, no final newline.
export const FIXTURE = '{"synthetic":true,"checkout":"demo-001","currency":"USD","amount":"1850.00","decision":"manual_review"}';
export const CASE_ID = "00000000-0000-4000-8000-000000000001";
export const CASES = Object.freeze([
  Object.freeze({id:CASE_ID,title:"Disputed checkout",text:FIXTURE,
    question:"Does the receipt in the report refer to the same assessment as the Jira issue?",
    steps:Object.freeze(["Check the case identifier and digest.","Recompute the fixture digest.","Confirm payment authorization separately; a matching digest does not prove authorization."])}),
  Object.freeze({id:"00000000-0000-4000-8000-000000000002",title:"Account-change review",
    text:'{"synthetic":true,"case":"demo-002","event":"account_change","new_device":true,"identity_check":"pending"}',
    question:"Does the report retain the correct account-change observation?",
    steps:Object.freeze(["Check case identity and reference equality.","Verify the public observation bytes.","Request independent identity verification; a new device is not proof of fraud."])}),
  Object.freeze({id:"00000000-0000-4000-8000-000000000003",title:"Withdrawal-fee complaint",
    text:'{"synthetic":true,"case":"demo-003","event":"withdrawal_fee_request","currency":"USD","amount":"250.00","source":"unverified"}',
    question:"Is the fee request observation represented consistently across the handoff?",
    steps:Object.freeze(["Check that the report references this complaint, not another case.","Verify the public observation bytes.","Review the source and request corroboration before reaching a conclusion."])})
]);
export function findCase(id) {
  return typeof id==="string" ? CASES.find(item=>item.id===id) ?? null : null;
}
