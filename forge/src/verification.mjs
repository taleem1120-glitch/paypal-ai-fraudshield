import {isVerificationTimestamp, parseReceipt} from "./receipt.mjs";

// Bound the local wait; this does not cancel an in-flight provider operation.
// Never retry automatically or accept a late response as verification evidence.
export async function invokeEvidenceRemote(invoke, request, timeoutMs = 15000) {
  if (!Number.isSafeInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 60000)
    throw Error("Invalid evidence request timeout.");
  let timer;
  try {
    const deadline = new Promise((_, reject) => {
      timer = setTimeout(() => reject(Error("Evidence request timed out.")), timeoutMs);
    });
    return await Promise.race([deadline, Promise.resolve().then(() => invoke(request))]);
  } catch {
    throw Error("Evidence service unavailable. Check access and retry.");
  } finally {
    clearTimeout(timer);
  }
}

export async function lookupReceipts(invoke, caseId) {
  if (typeof caseId !== "string" || caseId.length > 128) throw Error("Enter a valid case UUID.");
  const id = caseId.trim().toLowerCase();
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id))
    throw Error("Enter a valid case UUID.");
  const res = await invokeEvidenceRemote(invoke, {path: "/forge/cases/" + id + "/receipts", method: "GET"});
  if (res?.status !== 200 || !Array.isArray(res.body?.receipts) || res.body.receipts.length > 20)
    throw Error("Lookup unavailable. Check your account and case access.");
  const seen = new Set();
  return res.body.receipts.map(item => {
    const receipt = parseReceipt(JSON.stringify(item));
    if (receipt.case_id !== id) throw Error("Case mismatch.");
    if (seen.has(receipt.sha256)) throw Error("Duplicate evidence reference.");
    seen.add(receipt.sha256);
    return receipt;
  });
}

export async function verifyStored(invoke, receipt, surface = "jira") {
  if (!["jira", "confluence"].includes(surface)) throw Error("Unknown verification surface.");
  const ref = parseReceipt(JSON.stringify(receipt));
  const path = "/forge/cases/" + ref.case_id + "/receipts/" + ref.sha256 +
    (surface === "confluence" ? "/report-verify" : "/verify");
  const res = await invokeEvidenceRemote(invoke, {path, method:"POST"});
  if (res?.status === 409) throw Error("Integrity check failed. Review the original in FraudShield.");
  const body = res?.body;
  if (res?.status !== 200 || body?.verified !== true || body.case_id !== ref.case_id ||
      body.sha256 !== ref.sha256 || !isVerificationTimestamp(body.checked_at))
    throw Error("Verification unavailable. Check access and retry.");
  return body.checked_at;
}
