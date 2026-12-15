import {reviewEvidence as compare} from "./receipt-review.mjs";
import {parseReceipt,sameReceipt} from "./receipt.mjs";
import {fixtureRequest} from "./hosted-fixture.mjs";

// Comparing references does not verify original bytes or custody.
export function reviewSyntheticEvidence(payload) {
  const result = compare(payload);
  let fixtureReference = "not_checked";
  if (result.referenceMatch === "match") {
    const expected = fixtureRequest({method:"POST",path:"/forge/cases/pilot"}).body;
    fixtureReference = sameReceipt(parseReceipt(payload.jiraReceipt), expected) ? "match" : "mismatch";
  }
  return {...result, fixtureReference, scope:"public_synthetic_references_only",
    nextStep: fixtureReference === "match" ? "verify_public_fixture_in_panel" :
      fixtureReference === "mismatch" ? "use_builtin_public_fixture_receipt" :
      "review_references_before_linking"};
}
