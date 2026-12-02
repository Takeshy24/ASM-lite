"""Database-enforced append-only audit. Applied by startup and migrations."""
from sqlalchemy import text
from contextlib import nullcontext


def install_audit_guards(engine):
    with (nullcontext(engine) if hasattr(engine, 'execute') else engine.begin()) as conn:
        if engine.dialect.name == 'sqlite':
            for operation in ('UPDATE', 'DELETE'):
                conn.execute(text(f"CREATE TRIGGER IF NOT EXISTS audit_no_{operation.lower()} BEFORE {operation} ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log es inmutable'); END"))
        elif engine.dialect.name == 'postgresql':
            conn.execute(text("CREATE OR REPLACE FUNCTION reject_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'audit_log es inmutable'; END $$"))
            conn.execute(text('DROP TRIGGER IF EXISTS trg_audit_immutable ON audit_log'))
            conn.execute(text('CREATE TRIGGER trg_audit_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_log FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_mutation()'))
            conn.execute(text('REVOKE UPDATE, DELETE, TRUNCATE ON audit_log FROM PUBLIC'))
            conn.execute(text("""CREATE OR REPLACE FUNCTION log_finding_status_change() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
              IF NEW.status IS DISTINCT FROM OLD.status THEN
                INSERT INTO audit_log(ts, user_id, username, role, action, module, details)
                VALUES (now(), NULLIF(current_setting('app.user_id',true),'')::integer,
                  current_setting('app.username',true), current_setting('app.role',true),
                  'finding_status_change','asm',json_build_object('finding_id',NEW.id,'old',OLD.status,'new',NEW.status));
              END IF; RETURN NEW; END $$"""))
            conn.execute(text('DROP TRIGGER IF EXISTS trg_findings_status ON findings'))
            conn.execute(text('CREATE TRIGGER trg_findings_status AFTER UPDATE ON findings FOR EACH ROW EXECUTE FUNCTION log_finding_status_change()'))
