DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='migrival_cliente') THEN
    CREATE ROLE migrival_cliente NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
  ELSIF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='migrival_cliente'
      AND (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)) THEN
    RAISE EXCEPTION 'migrival_cliente ya existe con privilegios incompatibles. Revise el rol antes de instalar.';
  END IF;
END $$;
REVOKE ALL ON ALL TABLES IN SCHEMA migrival_app FROM PUBLIC, migrival_cliente;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA migrival_app FROM PUBLIC, migrival_cliente;
REVOKE ALL ON ALL ROUTINES IN SCHEMA migrival_app FROM PUBLIC, migrival_cliente;
REVOKE ALL ON ALL TABLES IN SCHEMA migrival_demo FROM migrival_cliente;
REVOKE ALL ON SCHEMA migrival_app FROM migrival_cliente;
GRANT USAGE ON SCHEMA migrival_app TO migrival_cliente;
-- Ninguna tabla se concede al usuario operativo. Cada CALL aplica el ámbito del actor.
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT p.oid::regprocedure AS firma FROM pg_proc p
    JOIN pg_namespace n ON n.oid=p.pronamespace
    WHERE n.nspname='migrival_app' AND p.prokind='p' AND p.proname LIKE 'sp_%'
  LOOP EXECUTE format('GRANT EXECUTE ON PROCEDURE %s TO migrival_cliente',r.firma); END LOOP;
END $$;
INSERT INTO migrival_app.migracion(version) VALUES (70) ON CONFLICT DO NOTHING;
