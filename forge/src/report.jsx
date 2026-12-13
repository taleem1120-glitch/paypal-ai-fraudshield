import React, {useState} from "react";
import ForgeReconciler, {Button, Heading, Label, SectionMessage, Text, TextArea, useConfig} from "@forge/react";
import {invokeRemote} from "@forge/bridge";
import {parseReceipt} from "./receipt.mjs";
import {verifyStored} from "./verification.mjs";
import {createSingleFlight} from "./single-flight.mjs";

function EvidenceReport({receipt}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Original has not been checked in this view.");
  const [status, setStatus] = useState("information");
  const [runExclusive] = useState(createSingleFlight);
  function verify() {
    return runExclusive(async () => {
      setBusy(true);
      setStatus("information");
      setMessage("Checking retained bytes…");
      try {
        const time = await verifyStored(invokeRemote, receipt, "confluence");
        setStatus("success");
        setMessage("Original bytes matched this receipt at " + time);
      } catch (error) {
        setStatus("warning");
        setMessage(error.message || "Verification unavailable.");
      } finally {
        setBusy(false);
      }
    });
  }
  return <>
    <Heading size="medium">FraudShield evidence reference</Heading><Text>Case {receipt.case_id}</Text>
    <Text>Original file SHA-256 {receipt.sha256}</Text>
    <Button onClick={verify} isDisabled={busy}>Verify original</Button>
    <SectionMessage appearance={status}><Text>{message}</Text></SectionMessage>
    <Text>A matching digest confirms byte equality, not source authenticity or a fraud verdict.</Text>
  </>;
}

function Report() {
  const config = useConfig();
  try {
    const receipt = parseReceipt(config?.receipt);
    return <EvidenceReport key={receipt.case_id + receipt.sha256} receipt={receipt} />;
  } catch { return <Text>Configure a valid FraudShield receipt for this report.</Text>; }
}
ForgeReconciler.render(<Report />);
ForgeReconciler.addConfig(<><Label labelFor="receipt">Receipt JSON (visible to page readers)</Label>
  <TextArea name="receipt" /></>);
