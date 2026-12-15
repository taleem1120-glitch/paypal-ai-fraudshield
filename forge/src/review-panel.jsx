import React,{useEffect,useState} from "react";
import {Button,Heading,Text,SectionMessage,Label,TextArea} from "@forge/react";
import {requestJira,invoke} from "@forge/bridge";
import {DECISIONS,readReview,saveReview,reviewState} from "./review-record.mjs";
import {createSingleFlight} from "./single-flight.mjs";
import {encodeHandoff} from "./handoff-record.mjs";
const invokeFixture=request=>invoke("fixtureRequest",request);
export function ReviewPanel({id,receipt,parentBusy}){
  const [record,setRecord]=useState(null);
  const [ready,setReady]=useState(false);
  const [busy,setBusy]=useState(true);
  const [message,setMessage]=useState("");
  const [error,setError]=useState(false);
  const [runExclusive]=useState(createSingleFlight);
  useEffect(()=>{
    let active=true;
    readReview(requestJira,id).then(value=>{if(active){setRecord(value);setReady(true);}})
      .catch(()=>{if(active){setError(true);setMessage("Saved review unavailable. Refresh before editing.");}})
      .finally(()=>{if(active)setBusy(false);});
    return()=>{active=false;};
  },[id]);
  function run(action){
    return runExclusive(async()=>{
      setBusy(true);setError(false);setMessage("");
      try{await action();}catch(e){setError(true);setMessage(e.message||"Review unavailable.");setReady(false);}
      finally{setBusy(false);}
    });
  }
  const state=reviewState(record,receipt);
  return <>
    <Heading size="small">4. Record reviewer disposition</Heading>
    <Text>Rechecks the linked public fixture before saving. This is a mutable Jira review note, not a custody audit or a fraud decision.</Text>
    {!ready?<Text>Saved review is unconfirmed.</Text>:record?<>
      <Text>{state==="stale_reference"?"Stale review — linked reference changed. Review again.":"Saved review for current reference (recheck before relying on it)."}</Text>
      <Text>{DECISIONS.find(d=>d.id===record.decision)?.label} · Reported check time {record.checked_at}</Text>
    </>:<Text>No saved review for this issue.</Text>}
    {ready && state==="current_reference" && <>
      <Label labelFor="review-handoff">5. Public review handoff for Confluence (copy JSON)</Label>
      <TextArea id="review-handoff" isReadOnly value={encodeHandoff(record,receipt)}/>
      <Text>Transferred disposition is an editable report, not a signed review or verified custody event.</Text>
    </>}
    <Button isDisabled={busy||parentBusy} onClick={()=>run(async()=>{setReady(false);setRecord(await readReview(requestJira,id));setReady(true);})}>Refresh saved review</Button>
    {DECISIONS.map(d=><Button key={d.id} isDisabled={busy||parentBusy||!ready} onClick={()=>run(async()=>{
      setReady(false);
      setRecord(await saveReview(requestJira,id,receipt,d.id,record,invokeFixture));
      setReady(true);setMessage("Review saved and read back. No fraud finding is asserted.");
    })}>{d.label}</Button>)}
    {message&&<SectionMessage appearance={error?"warning":"information"}><Text>{message}</Text></SectionMessage>}
  </>;
}
