import {parseReceipt,sameReceipt,isVerificationTimestamp,issueReceipt,verifyLinkedReceipt} from "./receipt.mjs";
import {syntheticJiraRequest} from "./synthetic-jira.mjs";
import {verifyStored} from "./verification.mjs";
import {findCase} from "./fixture-data.mjs";

export const DECISIONS=Object.freeze([
  Object.freeze({id:"needs_corroboration",label:"Request corroboration"}),
  Object.freeze({id:"escalate_review",label:"Escalate for review"}),
  Object.freeze({id:"ready_for_handoff",label:"Ready for handoff"})
]);
const validDecision=value=>DECISIONS.some(d=>d.id===value);
function parseRecord(value){
  if(!value||Array.isArray(value)||typeof value!=="object"||
    Object.keys(value).sort().join(",")!=="checked_at,decision,receipt,schema"||
    value.schema!=="fraudshield-synthetic-review-v1"||!validDecision(value.decision)||
    !isVerificationTimestamp(value.checked_at))throw Error("Invalid saved review.");
  const receipt=parseReceipt(JSON.stringify(value.receipt));
  if(!findCase(receipt.case_id))throw Error("Unknown public case in saved review.");
  return {schema:value.schema,receipt,decision:value.decision,checked_at:value.checked_at};
}
function pathFor(id){
  if(typeof id!=="string"&&!(typeof id==="number"&&Number.isSafeInteger(id)))throw Error("Issue unavailable.");
  const key=String(id);
  if(!/^[0-9]{1,20}$/.test(key))throw Error("Issue unavailable.");
  return "/rest/api/3/issue/"+key+"/properties/fraudshield.synthetic.review.v1";
}
export async function readReview(request,id){
  const path=pathFor(id);
  let value;
  try{
    const res=await request(path);
    if(res?.status===404)return null;
    if(!res?.ok)throw Error();
    value=(await res.json())?.value;
  }catch{throw Error("Cannot read saved review.");}
  return parseRecord(value);
}
export function reviewState(record,receipt){
  return !record?"missing":receipt&&sameReceipt(record.receipt,receipt)?"current_reference":"stale_reference";
}
function equal(a,b){return a===null||b===null?a===b:JSON.stringify(a)===JSON.stringify(b);}
// Mutable Jira property, not a signed or append-only audit record.
export async function saveReview(request,id,receipt,decision,expected,invoke){
  if(!validDecision(decision))throw Error("Invalid review decision.");
  const ref=Object.freeze(parseReceipt(JSON.stringify(receipt)));
  if(!findCase(ref.case_id))throw Error("Unknown public case.");
  const prior=expected===null?null:parseRecord(expected);
  const readReference=syntheticJiraRequest(request);
  if(!equal(await readReview(request,id),prior))throw Error("Saved review changed. Refresh before saving.");
  const time=await verifyLinkedReceipt(readReference,id,ref,current=>verifyStored(invoke,current));
  if(!equal(await readReview(request,id),prior))throw Error("Saved review changed. Refresh before saving.");
  if(!sameReceipt(await issueReceipt(readReference,id),ref))throw Error("Issue reference changed. Refresh before saving.");
  const candidate=parseRecord({schema:"fraudshield-synthetic-review-v1",receipt:ref,decision,checked_at:time});
  const path=pathFor(id);
  let res;
  try{
    res=await request(path,{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(candidate)});
  }catch{throw Error("Cannot confirm review save. Refresh before retrying.");}
  if(!res?.ok)throw Error("Cannot save review. Check issue edit permission.");
  const observed=await readReview(request,id);
  if(!equal(observed,candidate)||!sameReceipt(await issueReceipt(readReference,id),ref))
    throw Error("Saved review or reference changed. Refresh before relying on it.");
  return observed;
}
