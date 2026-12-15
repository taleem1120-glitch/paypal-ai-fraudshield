import {parseReceipt,isVerificationTimestamp} from "./receipt.mjs";
import {DECISIONS,reviewState} from "./review-record.mjs";
import {findCase} from "./fixture-data.mjs";

const schema="fraudshield-synthetic-handoff-v1";
function parseHandoff(text){
  if(typeof text!=="string"||text.length>768)throw Error("Invalid synthetic handoff.");
  let data;
  try{data=JSON.parse(text);}catch{throw Error("Invalid synthetic handoff.");}
  if(!data||Array.isArray(data)||typeof data!=="object"||
      Object.keys(data).sort().join(",")!=="case_id,checked_at,decision,schema,sha256"||
      data.schema!==schema||!DECISIONS.some(d=>d.id===data.decision)||
      !isVerificationTimestamp(data.checked_at)||
      (text.match(/"(?:[^"\\]|\\[\s\S])*"/g)??[]).length!==10)
    throw Error("Invalid synthetic handoff.");
  const receipt=parseReceipt(JSON.stringify({schema:"fraudshield-receipt-v1",case_id:data.case_id,sha256:data.sha256}));
  if(!findCase(receipt.case_id))throw Error("Unknown public case.");
  return {receipt,reportedDecision:data.decision,reportedCheckedAt:data.checked_at};
}
export function encodeHandoff(record,receipt){
  if(reviewState(record,receipt)!=="current_reference")throw Error("Current review reference required.");
  const text=JSON.stringify({schema,case_id:receipt.case_id,sha256:receipt.sha256,
    decision:record.decision,checked_at:record.checked_at});
  parseHandoff(text);
  return text;
}
// Legacy receipt-only configuration remains valid. Transferred disposition is a report,
// never proof that a Jira user wrote it, or that a previous check actually occurred.
export function parseReportReference(text){
  try{return {receipt:parseReceipt(text),reportedDecision:null,reportedCheckedAt:null};}
  catch{return parseHandoff(text);}
}
