import {parseReceipt} from "./receipt.mjs";

// A separate Jira property namespace for the public synthetic demo.
export function syntheticJiraRequest(request) {
  return (path, options) => {
    if (typeof path !== "string" || !/^\/rest\/api\/3\/issue\/[0-9]{1,20}\/properties\/fraudshield\.receipt\.v1$/.test(path))
      throw Error("Unexpected synthetic Jira property path.");
    // Limit this demo adapter to its intended read/write receipt operations.
    // Jira still enforces the real user's permissions; this is not authorization.
    if (options !== undefined) {
      if (!options || typeof options !== "object" || Array.isArray(options) ||
          !["GET", "PUT"].includes(options.method) ||
          (options.method === "GET" && options.body !== undefined))
        throw Error("Unexpected synthetic Jira request.");
      if (options.method === "PUT") parseReceipt(options.body);
    }
    return request(path.replace(/\/fraudshield\.receipt\.v1$/, "/fraudshield.synthetic.receipt.v1"), options);
  };
}
