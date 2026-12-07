-- Run only on isolated test database as fraudshield_app. All fixtures roll back.
DO $test$
DECLARE a text := gen_random_uuid()::text; b text := gen_random_uuid()::text; ca text := gen_random_uuid()::text; cb text := gen_random_uuid()::text; d text := encode(sha256(convert_to('synthetic evidence','UTF8')),'hex'); req text:=gen_random_uuid()::text;
BEGIN
  BEGIN
    IF current_user <> 'fraudshield_app' THEN RAISE EXCEPTION 'wrong role'; END IF;
    PERFORM set_config('app.tenant_id',a,true);
    INSERT INTO investigation_cases(id,tenant_id,title) VALUES(ca,a,'Synthetic A');
    INSERT INTO case_evidence(tenant_id,case_id,digest,payload,actor_id) VALUES(a,ca,d,convert_to('synthetic evidence','UTF8'),'synthetic');
    INSERT INTO transaction_receipts(tenant_id,case_id,request_id,digest) VALUES(a,ca,req,d);
    INSERT INTO audit_events(id,tenant_id,actor_id,event_type,object_type,object_id) VALUES(gen_random_uuid()::text,a,'synthetic','test','case',ca);
    BEGIN INSERT INTO case_evidence(tenant_id,case_id,digest,payload,actor_id) VALUES(a,ca,repeat('0',64),convert_to('mismatch','UTF8'),'synthetic'); RAISE EXCEPTION 'digest mismatch accepted'; EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN INSERT INTO transaction_receipts(tenant_id,case_id,request_id,digest) VALUES(a,ca,req,d); RAISE EXCEPTION 'duplicate receipt accepted'; EXCEPTION WHEN unique_violation THEN NULL; END;
    PERFORM set_config('app.tenant_id',b,true);
    INSERT INTO investigation_cases(id,tenant_id,title) VALUES(cb,b,'Synthetic B');
    IF EXISTS(SELECT 1 FROM investigation_cases WHERE id=ca) OR EXISTS(SELECT 1 FROM case_evidence WHERE case_id=ca) OR EXISTS(SELECT 1 FROM transaction_receipts WHERE case_id=ca) OR EXISTS(SELECT 1 FROM audit_events WHERE object_id=ca) THEN RAISE EXCEPTION 'cross-tenant read'; END IF;
    BEGIN INSERT INTO investigation_cases(id,tenant_id,title) VALUES(gen_random_uuid()::text,a,'Wrong tenant'); RAISE EXCEPTION 'cross tenant insert accepted'; EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN INSERT INTO case_evidence(tenant_id,case_id,digest,payload,actor_id) VALUES(b,ca,d,convert_to('synthetic evidence','UTF8'),'synthetic'); RAISE EXCEPTION 'cross tenant foreign key accepted'; EXCEPTION WHEN foreign_key_violation THEN NULL; END;
    PERFORM set_config('app.tenant_id',a,true);
    IF NOT EXISTS(SELECT 1 FROM case_evidence WHERE case_id=ca AND digest=d AND encode(sha256(payload),'hex')=d) THEN RAISE EXCEPTION 'own evidence not visible'; END IF;
    BEGIN UPDATE case_evidence SET payload=convert_to('tamper','UTF8') WHERE case_id=ca; RAISE EXCEPTION 'mutation accepted'; EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN UPDATE audit_events SET details_json='tamper' WHERE object_id=ca; RAISE EXCEPTION 'audit mutation accepted'; EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN UPDATE transaction_receipts SET digest=repeat('0',64) WHERE case_id=ca; RAISE EXCEPTION 'receipt mutation accepted'; EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    PERFORM set_config('app.tenant_id','',true);
    IF EXISTS(SELECT 1 FROM investigation_cases WHERE id IN(ca,cb)) OR EXISTS(SELECT 1 FROM case_evidence WHERE case_id=ca) OR EXISTS(SELECT 1 FROM transaction_receipts WHERE case_id=ca) OR EXISTS(SELECT 1 FROM audit_events WHERE object_id=ca) OR EXISTS(SELECT 1 FROM tenant_memberships) THEN RAISE EXCEPTION 'missing-context read'; END IF;
    RAISE EXCEPTION USING ERRCODE='PZ001', MESSAGE='intentional rollback';
  EXCEPTION WHEN SQLSTATE 'PZ001' THEN NULL;
  END;
  PERFORM set_config('app.tenant_id',a,true);
  IF EXISTS(SELECT 1 FROM investigation_cases WHERE id=ca) THEN RAISE EXCEPTION 'rollback failed'; END IF;
  PERFORM set_config('app.tenant_id',b,true);
  IF EXISTS(SELECT 1 FROM investigation_cases WHERE id=cb) THEN RAISE EXCEPTION 'rollback failed'; END IF;
END $test$;
