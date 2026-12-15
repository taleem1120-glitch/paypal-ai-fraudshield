import {createHash} from "node:crypto";
import {FIXTURE,CASE_ID,findCase} from "./fixture-data.mjs";
export {FIXTURE,CASE_ID};
const respond = (status,body) => ({status,body});
export function fixtureReceipt(id) {
  const item=findCase(id);
  return item ? {schema:"fraudshield-receipt-v1",case_id:item.id,
    sha256:createHash("sha256").update(item.text,"utf8").digest("hex")} : null;
}
// No external calls, customer data, storage access or user-controlled hash input.
export function fixtureRequest(request) {
  if (!request || typeof request !== "object" || Array.isArray(request) ||
      Object.keys(request).sort().join(",") !== "method,path" ||
      typeof request.path !== "string" || request.path.length > 180 ||
      typeof request.method !== "string") return respond(400,{error:"invalid_request"});
  const {path,method}=request;
  if(path==="/forge/cases/pilot" && method==="POST")return respond(200,fixtureReceipt(CASE_ID));
  const matched=/^\/forge\/cases\/([a-f0-9-]{36})\/receipts(?:\/([a-f0-9]{64})\/(verify|report-verify))?$/.exec(path);
  if(!matched || matched[0]!==path)return respond(404,{error:"fixture_route_not_found"});
  const ref=fixtureReceipt(matched[1]);
  if(!ref)return respond(404,{error:"fixture_route_not_found"});
  if(method==="GET" && !matched[2])return respond(200,{receipts:[ref]});
  if(method==="POST" && matched[2]){
    if(matched[2]!==ref.sha256)return respond(409,{error:"fixture_digest_mismatch"});
    return respond(200,{verified:true,case_id:ref.case_id,sha256:ref.sha256,checked_at:new Date().toISOString()});
  }
  return respond(404,{error:"fixture_route_not_found"});
}
