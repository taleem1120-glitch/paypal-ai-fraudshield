import {createHash} from "node:crypto";

import {FIXTURE,CASE_ID} from "./fixture-data.mjs";
export {FIXTURE,CASE_ID};
const root = "/forge/cases/" + CASE_ID + "/receipts";
const receipt = () => ({schema:"fraudshield-receipt-v1",case_id:CASE_ID,
  sha256:createHash("sha256").update(FIXTURE,"utf8").digest("hex")});
const respond = (status,body) => ({status,body});

// No data access, network, account mapping, storage or user-controlled hash input.
export function fixtureRequest(request) {
  if (!request || typeof request !== "object" || Array.isArray(request) ||
      Object.keys(request).sort().join(",") !== "method,path" ||
      typeof request.path !== "string" || request.path.length > 180 ||
      typeof request.method !== "string") return respond(400,{error:"invalid_request"});
  const {path,method} = request;
  const ref = receipt();
  if (path === "/forge/cases/pilot" && method === "POST") return respond(200,ref);
  if (path === root && method === "GET") return respond(200,{receipts:[ref]});
  if (method === "POST" && (path === root+"/"+ref.sha256+"/verify" ||
      path === root+"/"+ref.sha256+"/report-verify"))
    return respond(200,{verified:true,case_id:ref.case_id,sha256:ref.sha256,checked_at:new Date().toISOString()});
  if (method === "POST" && new RegExp("^"+root+"/[a-f0-9]{64}/(verify|report-verify)$").test(path))
    return respond(409,{error:"fixture_digest_mismatch"});
  return respond(404,{error:"fixture_route_not_found"});
}
