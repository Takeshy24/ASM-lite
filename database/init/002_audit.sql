REVOKE UPDATE, DELETE, TRUNCATE ON audit_log FROM PUBLIC;
CREATE OR REPLACE FUNCTION reject_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'audit_log es inmutable'; END $$;
DROP TRIGGER IF EXISTS trg_audit_immutable ON audit_log;
CREATE TRIGGER trg_audit_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_log
FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_mutation();
CREATE OR REPLACE FUNCTION log_finding_status_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status IS DISTINCT FROM OLD.status THEN
    INSERT INTO audit_log(ts,user_id,username,role,action,module,details)
    VALUES(now(),NULLIF(current_setting('app.user_id',true),'')::integer,
      current_setting('app.username',true),current_setting('app.role',true),
      'finding_status_change','asm',json_build_object('finding_id',NEW.id,'old',OLD.status,'new',NEW.status));
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS trg_findings_status ON findings;
CREATE TRIGGER trg_findings_status AFTER UPDATE ON findings FOR EACH ROW EXECUTE FUNCTION log_finding_status_change();
