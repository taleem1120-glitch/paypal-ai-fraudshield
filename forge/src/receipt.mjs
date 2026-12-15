const utcTimestamp = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d{1,6})?(?:Z|\+00:00)$/;

export function isVerificationTimestamp(value) {
  const match = typeof value === "string" && utcTimestamp.exec(value);
  if (!match) return false;
  const time = Date.parse(value);
  return Number.isFinite(time) && new Date(time).toISOString().slice(0, 19) === match[1];
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
export function parseReceipt(text) {
  if (typeof text !== "string" || text.length > 512) throw Error("Invalid receipt.");
  let value;
  try { value = JSON.parse(text); }
  catch { throw Error("Invalid receipt."); }
  if (!value || Object.keys(value).sort().join(",") !== "case_id,schema,sha256" ||
      value.schema !== "fraudshield-receipt-v1" || typeof value.case_id !== "string" ||
      typeof value.sha256 !== "string" || !uuid.test(value.case_id) ||
      !/^[a-f0-9]{64}$/.test(value.sha256)) throw Error("Invalid receipt.");
  // A valid receipt is a flat object with exactly three string keys and values.
  // JSON.parse accepts duplicate names; reject extra string tokens after parsing.
  if ((text.match(/"(?:[^"\\]|\\[\s\S])*"/g) ?? []).length !== 6) throw Error("Invalid receipt.");
  return {schema: value.schema, case_id: value.case_id, sha256: value.sha256};
}
export async function issueReceipt(request, id, input) {
  if (typeof id !== "string" && !(typeof id === "number" && Number.isSafeInteger(id)))
    throw Error("Issue unavailable.");
  const issueId = String(id);
  if (!/^[0-9]{1,20}$/.test(issueId)) throw Error("Issue unavailable.");
  const url = "/rest/api/3/issue/" + issueId + "/properties/fraudshield.receipt.v1";
  if (input !== undefined) {
    const receipt = parseReceipt(input);
    try {
      const response = await request(url, {method: "PUT", headers: {"Content-Type": "application/json"},
                                           body: JSON.stringify(receipt)});
      if (!response?.ok) throw Error();
    } catch {
      throw Error("Could not save receipt.");
    }
    return receipt;
  }
  try {
    const response = await request(url);
    if (response?.status === 404) return null;
    if (!response?.ok) throw Error();
    return parseReceipt(JSON.stringify((await response.json())?.value));
  } catch {
    throw Error("Cannot read receipt.");
  }
}

export function sameReceipt(a, b) {
  if (a === null || b === null) return a === b;
  return a.case_id === b.case_id && a.sha256 === b.sha256 && a.schema === b.schema;
}

// Detect visible concurrent changes before writing and verify the saved reference.
// Jira issue properties do not provide an atomic compare-and-set here.
export async function saveReviewedReceipt(request, id, receipt, expected, verify) {
  const candidate = Object.freeze(parseReceipt(JSON.stringify(receipt)));
  const reviewed = expected === null ? null : Object.freeze(parseReceipt(JSON.stringify(expected)));
  if (!sameReceipt(await issueReceipt(request, id), reviewed))
    throw Error("The issue reference changed. Refresh the receipt and review before linking.");
  const time = await verify(candidate);
  if (!isVerificationTimestamp(time))
    throw Error("Verification timestamp unavailable. No reference was saved.");
  if (!sameReceipt(await issueReceipt(request, id), reviewed))
    throw Error("The issue reference changed during verification. Refresh and review before linking.");
  await issueReceipt(request, id, JSON.stringify(candidate));
  const saved = await issueReceipt(request, id);
  if (!sameReceipt(saved, candidate))
    throw Error("The saved reference changed. Refresh the receipt before continuing.");
  return {saved, time};
}

export async function verifyLinkedReceipt(request, id, expected, verify) {
  const reviewed = expected === null ? null : Object.freeze(parseReceipt(JSON.stringify(expected)));
  const observed = await issueReceipt(request, id);
  const current = observed === null ? null : Object.freeze(observed);
  if (!current || !sameReceipt(current, reviewed))
    throw Error("The issue reference changed. Refresh the receipt before verifying.");
  const time = await verify(current);
  if (!isVerificationTimestamp(time)) throw Error("Verification timestamp unavailable.");
  if (!sameReceipt(await issueReceipt(request, id), current))
    throw Error("The issue reference changed during verification. Refresh the receipt and verify again.");
  return time;
}
