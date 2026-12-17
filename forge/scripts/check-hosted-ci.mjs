import {execFileSync} from "node:child_process";
import {pathToFileURL} from "node:url";

const REPO = "taleem1120-glitch/paypal-ai-fraudshield";
const APPROVED_BRANCHES = new Set([
  "engineering/codegeist-hosted-demo",
  "engineering/codegeist-judge-handoff-20261216",
  "engineering/codegeist-integrated-security-rovo-20261217",
]);
const WORKFLOW = ".github/workflows/codegeist-hosted-demo.yml";
const SHA = /^[0-9a-f]{40}$/;
const positive = n => Number.isSafeInteger(n) && n > 0;

// Read-only CI gate, never a deployment or an authorization.
export function checkHostedCi({revision,expectedRevision,branch,dirty,pages}) {
  if (typeof revision !== "string" || !SHA.test(revision) || revision !== expectedRevision)
    throw Error("Exact approved revision required.");
  if (!APPROVED_BRANCHES.has(branch) || dirty !== false) throw Error("Clean dedicated hosted branch required.");
  if (!Array.isArray(pages) || !pages.length) throw Error("Missing workflow pages.");
  const matching=[];
  for (const page of pages) {
    if (!page || !Array.isArray(page.workflow_runs)) throw Error("Malformed workflow page.");
    for (const run of page.workflow_runs) {
      if (!run || typeof run !== "object") throw Error("Malformed workflow run.");
      if (run.head_sha !== revision || run.head_branch !== branch || run.event !== "push") continue;
      if (run.path !== WORKFLOW || run.repository?.full_name !== REPO ||
          run.head_repository?.full_name !== REPO ||
          !positive(run.id) || !positive(run.run_attempt))
        throw Error("Unexpected matching workflow identity.");
      matching.push(run);
    }
  }
  if (!matching.length) throw Error("No matching push CI.");
  matching.sort((a,b)=>b.id-a.id || b.run_attempt-a.run_attempt);
  const latest=matching[0];
  if(matching.filter(r=>r.id===latest.id && r.run_attempt===latest.run_attempt).length!==1)
    throw Error("Ambiguous latest run.");
  if (latest.status !== "completed" || latest.conclusion !== "success")
    throw Error("Latest matching push CI has not succeeded.");
  return {revision,branch,workflow:WORKFLOW,runId:latest.id,attempt:latest.run_attempt,
    scope:"offline_ci_only",liveDeployment:"not_checked",billing:"not_checked",judgeInstallation:"not_checked"};
}

function run(command,args,cwd) {
  return execFileSync(command,args,{cwd,encoding:"utf8",timeout:45000,maxBuffer:8*1024*1024}).trim();
}
function main() {
  const expectedRevision=process.argv[2];
  if(process.argv.length!==3 || typeof expectedRevision!=="string" || !SHA.test(expectedRevision))
    throw Error("Usage: node forge/scripts/check-hosted-ci.mjs APPROVED_40_CHARACTER_SHA");
  const cwd=run("git",["rev-parse","--show-toplevel"]);
  const revision=run("git",["rev-parse","HEAD"],cwd);
  const branch=run("git",["branch","--show-current"],cwd);
  const dirty=run("git",["status","--porcelain","--untracked-files=all"],cwd)!=="";
  if(revision!==expectedRevision || !APPROVED_BRANCHES.has(branch) || dirty)
    throw Error("Clean approved hosted branch required before querying GitHub.");
  const url="repos/"+REPO+"/actions/workflows/codegeist-hosted-demo.yml/runs?head_sha="+revision+
    "&event=push&branch="+encodeURIComponent(branch)+"&per_page=100";
  const pages=JSON.parse(run("gh",["api","--paginate","--slurp",url],cwd));
  // Recheck working tree identity after the API call.
  if(run("git",["rev-parse","HEAD"],cwd)!==revision ||
     run("git",["branch","--show-current"],cwd)!==branch ||
     run("git",["status","--porcelain","--untracked-files=all"],cwd)!=="")
    throw Error("Worktree changed during the check.");
  console.log(JSON.stringify(checkHostedCi({revision,expectedRevision,branch,dirty,pages}),null,2));
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  try{main();}catch(error){console.error("Hosted CI gate refused:",error.message);process.exitCode=1;}
}
