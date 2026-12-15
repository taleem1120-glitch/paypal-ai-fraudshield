import React, {useState} from "react";
import ForgeReconciler, {Button, Heading, Label, SectionMessage, Text, TextArea, useConfig} from "@forge/react";
import {invoke} from "@forge/bridge";
import {parseReportReference} from "./handoff-record.mjs";
import {DECISIONS} from "./review-record.mjs";
import {verifyStored} from "./verification.mjs";
import {createSingleFlight} from "./single-flight.mjs";
import {findCase} from "./fixture-data.mjs";
const invokeRemote = request => invoke("fixtureRequest", request);

function EvidenceReport({receipt,reportedDecision,reportedCheckedAt}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Public fixture has not been checked in this view.");
  const [status, setStatus] = useState("information");
  const [runExclusive] = useState(createSingleFlight);
  function verify() {
    return runExclusive(async () => {
      setBusy(true);
      setStatus("information");
      setMessage("Checking public fixture bytes…");
      try {
        const time = await verifyStored(invokeRemote, receipt, "confluence");
        setStatus("success");
        setMessage("Public synthetic fixture bytes matched this receipt at " + time);
      } catch (error) {
        setStatus("warning");
        setMessage(error.message || "Verification unavailable.");
      } finally {
        setBusy(false);
      }
    });
  }
  const scenario=findCase(receipt.case_id);
  return <>
    <SectionMessage appearance="warning"><Text>PUBLIC SYNTHETIC DEMO ONLY. Do not paste actual case references.</Text></SectionMessage>
    <Heading size="medium">FraudShield synthetic reference</Heading><Text>Case {receipt.case_id}</Text>
    <Text>Referenced SHA-256 {receipt.sha256}</Text>
    {scenario ? <>
      <Heading size="small">{scenario.title}</Heading>
      <Text>{scenario.question}</Text>
      <Label labelFor="report-fixture">Exact public fixture text (UTF-8, no trailing newline)</Label>
      <TextArea id="report-fixture" isReadOnly value={scenario.text} />
      {scenario.steps.map(step => <Text key={step}>{step}</Text>)}
    </> : <SectionMessage appearance="warning"><Text>Unknown public case. No fixture available.</Text></SectionMessage>}
    {reportedDecision && <>
      <Heading size="small">Transferred reviewer disposition (unverified)</Heading>
      <Text>{DECISIONS.find(d=>d.id===reportedDecision)?.label}</Text>
      <Text>Reported check time: {reportedCheckedAt}</Text>
      <Text>This text does not authenticate the reviewer, prove a previous check, or establish a fraud finding. Run the fixture check below.</Text>
    </>}
    <Button onClick={verify} isDisabled={busy || !scenario}>Verify public fixture</Button>
    <SectionMessage appearance={status}><Text>{message}</Text></SectionMessage>
    <Text>Synthetic demonstration only. A matching digest confirms public fixture byte equality; no enterprise custody or source authentication.</Text>
  </>;
}

function Report() {
  const config = useConfig();
  try {
    const details = parseReportReference(config?.receipt);
    const {receipt,reportedDecision,reportedCheckedAt}=details;
    return <EvidenceReport key={receipt.case_id+receipt.sha256+reportedDecision+reportedCheckedAt} {...details} />;
  } catch { return <Text>Configure a valid public synthetic receipt or review handoff.</Text>; }
}
ForgeReconciler.render(<Report />);
ForgeReconciler.addConfig(<><Label labelFor="receipt">Public synthetic receipt or review handoff JSON (visible to page readers)</Label>
  <TextArea name="receipt" /></>);
