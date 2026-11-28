import React, {useState} from "react";
import ForgeReconciler, {Button, Label, Text, TextArea, useConfig} from "@forge/react";
import {invokeRemote} from "@forge/bridge";
import {parseReceipt} from "./receipt.mjs";
import {verifyStored} from "./verification.mjs";

function EvidenceReport({receipt}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Original has not been checked in this view.");
  async function verify() {
    setBusy(true);
    setMessage("Checking retained bytes…");
    try {
      const time = await verifyStored(invokeRemote, receipt, "confluence");
      setMessage("Original bytes matched this receipt at " + time);
    } catch (error) {
      setMessage(error.message || "Verification unavailable.");
    } finally {
      setBusy(false);
    }
  }
  return <>
    <Text>FraudShield evidence reference</Text><Text>Case {receipt.case_id}</Text>
    <Text>Original file SHA-256 {receipt.sha256}</Text>
    <Button onClick={verify} isDisabled={busy}>Verify original</Button>
    <Text>{message}</Text>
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
