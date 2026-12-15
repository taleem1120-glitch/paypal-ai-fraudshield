// A separate Jira property namespace for the public synthetic demo.
export function syntheticJiraRequest(request) {
  return (path, options) => {
    if (typeof path !== "string" || !/^\/rest\/api\/3\/issue\/[0-9]{1,20}\/properties\/fraudshield\.receipt\.v1$/.test(path))
      throw Error("Unexpected synthetic Jira property path.");
    return request(path.replace(/\/fraudshield\.receipt\.v1$/, "/fraudshield.synthetic.receipt.v1"), options);
  };
}
