import React, {useEffect, useState} from "react";
import ForgeReconciler, {Button, Heading, Label, SectionMessage, Text, TextArea, useProductContext} from "@forge/react";
import {invoke, requestJira as jiraRequest} from "@forge/bridge";
import {issueReceipt, parseReceipt, verifyLinkedReceipt, saveReviewedReceipt} from "./receipt.mjs";
import {invokeEvidenceRemote, lookupReceipts, verifyStored} from "./verification.mjs";
import {createSingleFlight} from "./single-flight.mjs";
import {FIXTURE} from "./fixture-data.mjs";
import {syntheticJiraRequest} from "./synthetic-jira.mjs";
const invokeRemote = request => invoke("fixtureRequest", request);
const requestJira = syntheticJiraRequest(jiraRequest);

function Panel({id}) {
  const [input, setInput] = useState("");
  const [linked, setLinked] = useState(null);
  const [choices, setChoices] = useState([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(true);
  const [failed, setFailed] = useState(false);
  const [readable, setReadable] = useState(false);
  const [runExclusive] = useState(createSingleFlight);
  useEffect(() => {
    let active = true;
    issueReceipt(requestJira, id).then(value => { if (active) { setLinked(value); setReadable(true); } })
      .catch(() => {if (active) {setFailed(true); setMessage("Cannot read this issue’s receipt.");}})
      .finally(() => active && setBusy(false));
    return () => {active = false;};
  }, [id]);

  function run(action) {
    return runExclusive(async () => {
      setBusy(true);
      setMessage("");
      setFailed(false);
      try { await action(); }
      catch (error) { setFailed(true); setMessage(error.message || "Request failed."); }
      finally { setBusy(false); }
    });
  }
  async function lookup() {
    setChoices([]);
    const found = input.trim().startsWith("{") ? [parseReceipt(input.trim())]
      : await lookupReceipts(invokeRemote, input);
    setChoices(found);
    if (!found.length) setMessage("No accessible evidence found.");
  }
  async function link(receipt) {
    setReadable(false);
    const {saved, time} = await saveReviewedReceipt(requestJira, id, receipt, linked,
      candidate => verifyStored(invokeRemote, candidate));
    setLinked(saved);
    setReadable(true);
    setChoices([]);
    setMessage("Linked. Public synthetic fixture bytes verified at " + time);
  }
  return <>
    <SectionMessage appearance="warning"><Text>PUBLIC SYNTHETIC DEMO ONLY. No customer evidence or enterprise authorization claims.</Text></SectionMessage>
    <Heading size="medium">FraudShield synthetic demo</Heading>
    <Label labelFor="public-fixture">Exact public fixture text (UTF-8, no trailing newline)</Label>
    <TextArea id="public-fixture" isReadOnly value={FIXTURE} />
    <Text>{!readable ? "Current issue reference is unconfirmed. Refresh before linking or verification." :
      linked ? "Linked case " + linked.case_id + " · SHA-256 " + linked.sha256 : "No linked receipt displayed."}</Text>
    <Button isDisabled={busy} onClick={() => run(async () => {
      setReadable(false);
      setChoices([]);
      setLinked(await issueReceipt(requestJira, id));
      setReadable(true);
      setMessage("Current issue reference refreshed.");
    })}>Refresh issue receipt</Button>
    {readable && linked && <>
      <Label labelFor="saved-receipt">Receipt for the Confluence report</Label>
      <TextArea id="saved-receipt" isReadOnly value={JSON.stringify(linked)} />
    </>}
    {readable && linked && <Button isDisabled={busy} onClick={() => run(async () => {
      setReadable(false);
      const time = await verifyLinkedReceipt(requestJira, id, linked,
        current => verifyStored(invokeRemote, current));
      setReadable(true);
      setMessage("Public synthetic fixture bytes matched the issue receipt observed before and after verification at " + time);
    })}>Verify linked fixture</Button>}
    {readable && !linked && <Button isDisabled={busy} onClick={() => run(async () => {
      setChoices([]);
      const result = await invokeEvidenceRemote(invokeRemote, {path: "/forge/cases/pilot", method: "POST"});
      if (result?.status !== 200) throw Error("Synthetic fixture unavailable.");
      const sample = parseReceipt(JSON.stringify(result.body));
      setInput(sample.case_id);
      setChoices([sample]);
      setMessage("Public synthetic checkout case prepared. Verify the fixture to link it to this issue.");
    })}>Open synthetic pilot case</Button>}
    <Text>Only the built-in public synthetic case is available. Paste its receipt or enter its case UUID. Linking replaces this issue’s synthetic reference.</Text>
    <Label labelFor="evidence-input">Case UUID or receipt JSON</Label>
    <TextArea id="evidence-input" value={input} isDisabled={busy} onChange={event => {setInput(event.target.value); setChoices([]); setMessage(""); setFailed(false);}} />
    <Button isDisabled={busy || !input.trim()} onClick={() => run(lookup)}>Find evidence</Button>
    {choices.map(item => <React.Fragment key={item.sha256}>
      <Text>{item.sha256}</Text>
      <Button isDisabled={busy || !readable} onClick={() => run(() => link(item))}>Verify and link</Button>
    </React.Fragment>)}
    {busy ? <Text>Working… Please keep this panel open.</Text> : message && <SectionMessage appearance={failed ? "warning" : "information"}><Text>{message}</Text></SectionMessage>}
    <Text>Synthetic demonstration only. No enterprise evidence store, custody audit, or fraud verdict. Never enter real case data.</Text>
  </>;
}
function Issue() {
  const id = useProductContext()?.extension?.issue?.id;
  return id ? <Panel key={id} id={id} /> : <Text>Loading issue…</Text>;
}
ForgeReconciler.render(<Issue />);
