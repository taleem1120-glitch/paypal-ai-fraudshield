import React, {useEffect, useState} from "react";
import ForgeReconciler, {Button, Heading, Label, SectionMessage, Text, TextArea, useProductContext} from "@forge/react";
import {invoke, requestJira as jiraRequest} from "@forge/bridge";
import {issueReceipt, parseReceipt, verifyLinkedReceipt, saveReviewedReceipt} from "./receipt.mjs";
import {lookupReceipts, verifyStored} from "./verification.mjs";
import {createSingleFlight} from "./single-flight.mjs";
import {CASES,findCase} from "./fixture-data.mjs";
import {syntheticJiraRequest} from "./synthetic-jira.mjs";
import {ReviewPanel} from "./review-panel.jsx";
const invokeRemote = request => invoke("fixtureRequest", request);
const requestJira = syntheticJiraRequest(jiraRequest);

function Panel({id}) {
  const [input, setInput] = useState("");
  const [selected, setSelected] = useState(null);
  const [linked, setLinked] = useState(null);
  const [choices, setChoices] = useState([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(true);
  const [failed, setFailed] = useState(false);
  const [readable, setReadable] = useState(false);
  const [runExclusive] = useState(createSingleFlight);
  useEffect(() => {
    let active = true;
    issueReceipt(requestJira, id).then(value => { if (active) { setLinked(value); setSelected(value?.case_id ?? null); setReadable(true); } })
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
    setSelected(found[0]?.case_id ?? null);
    if (!found.length) setMessage("No accessible evidence found.");
  }
  async function link(receipt) {
    setReadable(false);
    const {saved, time} = await saveReviewedReceipt(requestJira, id, receipt, linked,
      candidate => verifyStored(invokeRemote, candidate));
    setLinked(saved);
    setSelected(saved.case_id);
    setReadable(true);
    setChoices([]);
    setMessage("Linked. Public synthetic fixture bytes verified at " + time);
  }
  const scenario = findCase(selected);
  return <>
    <SectionMessage appearance="warning"><Text>PUBLIC SYNTHETIC DEMO ONLY. No customer evidence or enterprise authorization claims.</Text></SectionMessage>
    <Heading size="medium">FraudShield synthetic demo</Heading>
    <Heading size="small">1. Select a public investigation scenario</Heading>
    {CASES.map(item => <Button key={item.id} isDisabled={busy} onClick={() => run(async () => {
      setSelected(item.id); setInput(item.id); setChoices([]);
      setChoices(await lookupReceipts(invokeRemote,item.id));
      setMessage("Selected "+item.title+". Review the fixture and link its receipt.");
    })}>{item.title}</Button>)}
    {scenario && <>
      <Text>{scenario.question}</Text>
      <Label labelFor="public-fixture">Exact public fixture text (UTF-8, no trailing newline)</Label>
      <TextArea id="public-fixture" isReadOnly value={scenario.text} />
      {scenario.steps.map(step => <Text key={step}>{step}</Text>)}
    </>}
    <Heading size="small">2. Review and link the reference</Heading>
    <Text>{!readable ? "Current issue reference is unconfirmed. Refresh before linking or verification." :
      linked ? "Linked case " + linked.case_id + " · SHA-256 " + linked.sha256 : "No linked receipt displayed."}</Text>
    <Button isDisabled={busy} onClick={() => run(async () => {
      setReadable(false);
      setChoices([]);
      const current = await issueReceipt(requestJira, id);
      setLinked(current); setSelected(current?.case_id ?? null);
      setReadable(true);
      setMessage("Current issue reference refreshed.");
    })}>Refresh issue receipt</Button>
    {readable && linked && <>
      <Label labelFor="saved-receipt">3. Linked receipt for the Confluence report</Label>
      <TextArea id="saved-receipt" isReadOnly value={JSON.stringify(linked)} />
    </>}
    {readable && linked && <Button isDisabled={busy} onClick={() => run(async () => {
      setReadable(false);
      const time = await verifyLinkedReceipt(requestJira, id, linked,
        current => verifyStored(invokeRemote, current));
      setReadable(true); setSelected(linked.case_id);
      setMessage("Public synthetic fixture bytes matched the issue receipt observed before and after verification at " + time);
    })}>Verify linked fixture</Button>}
    <Text>Choose one of the public cases or paste its reference. Linking explicitly replaces this issue’s synthetic reference.</Text>
    <Label labelFor="evidence-input">Case UUID or receipt JSON</Label>
    <TextArea id="evidence-input" value={input} isDisabled={busy} onChange={event => {setInput(event.target.value); setSelected(null); setChoices([]); setMessage(""); setFailed(false);}} />
    <Button isDisabled={busy || !input.trim()} onClick={() => run(lookup)}>Find evidence</Button>
    {choices.map(item => <React.Fragment key={item.sha256}>
      <Text>{findCase(item.case_id)?.title ?? "Unrecognized public case"} · {item.sha256}</Text>
      <Button isDisabled={busy || !readable} onClick={() => run(() => link(item))}>Verify and link</Button>
    </React.Fragment>)}
    {readable && linked && findCase(linked.case_id) && <ReviewPanel key={linked.case_id+linked.sha256} id={id} receipt={linked} parentBusy={busy}/>}
    {busy ? <Text>Working… Please keep this panel open.</Text> : message && <SectionMessage appearance={failed ? "warning" : "information"}><Text>{message}</Text></SectionMessage>}
    <Text>Synthetic demonstration only. No enterprise evidence store, custody audit, or fraud verdict. Never enter real case data.</Text>
  </>;
}
function Issue() {
  const id = useProductContext()?.extension?.issue?.id;
  return id ? <Panel key={id} id={id} /> : <Text>Loading issue…</Text>;
}
ForgeReconciler.render(<Issue />);
