-- Aplicar con una cuenta administradora tras el respaldo.
-- Los cinco objetos del modelo deben existir antes de esta migración.
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['trabajador','telefono_trabajador','tipo_permiso','solicitud_permiso','autorizacion']
  LOOP
    IF to_regclass(format('migrival_demo.%I', t)) IS NULL THEN
      RAISE EXCEPTION 'Falta migrival_demo.%. Revise la base seleccionada.', t;
    END IF;
  END LOOP;
END $$;
CREATE SCHEMA IF NOT EXISTS migrival_app;
REVOKE ALL ON SCHEMA migrival_app FROM PUBLIC;
ALTER TABLE migrival_demo.trabajador ADD COLUMN IF NOT EXISTS activo boolean NOT NULL DEFAULT true;
ALTER TABLE migrival_demo.tipo_permiso ADD COLUMN IF NOT EXISTS activo boolean NOT NULL DEFAULT true;
ALTER TABLE migrival_demo.solicitud_permiso ADD COLUMN IF NOT EXISTS revision integer NOT NULL DEFAULT 1;
CREATE TABLE IF NOT EXISTS migrival_app.cuenta (
  usuario text PRIMARY KEY CHECK (usuario ~ '^mv_[a-z0-9_]{3,40}$'),
  dni char(8) NOT NULL UNIQUE REFERENCES migrival_demo.trabajador(dni),
  rol text NOT NULL CHECK (rol IN ('TRABAJADOR','SUPERVISOR','GERENCIA')),
  clave_hash text NOT NULL,
  activo boolean NOT NULL DEFAULT true,
  creado_en timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS migrival_app.auditoria (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  fecha timestamptz NOT NULL DEFAULT clock_timestamp(),
  usuario text NOT NULL DEFAULT session_user,
  entidad text NOT NULL,
  operacion text NOT NULL,
  anterior jsonb,
  nuevo jsonb
);
CREATE TABLE IF NOT EXISTS migrival_app.folio (
  anio integer PRIMARY KEY,
  ultimo integer NOT NULL CHECK (ultimo BETWEEN 0 AND 9999)
);
CREATE TABLE IF NOT EXISTS migrival_app.migracion (
  version integer PRIMARY KEY,
  aplicado_en timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION migrival_app.identidad()
RETURNS migrival_app.cuenta
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, migrival_app, migrival_demo, pg_temp
AS $$
DECLARE c migrival_app.cuenta;
BEGIN
  SELECT u.* INTO c FROM migrival_app.cuenta u
    JOIN migrival_demo.trabajador t ON t.dni=u.dni
    WHERE u.usuario=session_user AND u.activo AND t.activo;
  IF NOT FOUND THEN RAISE EXCEPTION 'Cuenta no habilitada para operar.' USING ERRCODE='42501'; END IF;
  RETURN c;
END $$;

CREATE OR REPLACE FUNCTION migrival_app.exigir_gerencia() RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  IF (migrival_app.identidad()).rol <> 'GERENCIA' THEN
    RAISE EXCEPTION 'Operación exclusiva de Gerencia.' USING ERRCODE='42501';
  END IF;
END $$;

CREATE OR REPLACE FUNCTION migrival_app.puede_ver(p_dni text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta := migrival_app.identidad();
BEGIN
  RETURN c.rol='GERENCIA' OR c.dni=p_dni OR (
    c.rol='SUPERVISOR' AND EXISTS (
      SELECT 1 FROM migrival_demo.trabajador WHERE dni=p_dni AND dni_supervisor=c.dni
    )
  );
END $$;

CREATE OR REPLACE PROCEDURE migrival_app.sp_sesion(INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta := migrival_app.identidad();
BEGIN
  OPEN p_cursor FOR SELECT c.usuario, c.dni, c.rol, c.clave_hash,
    concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS nombre
    FROM migrival_demo.trabajador t WHERE t.dni=c.dni;
END $$;

CREATE OR REPLACE PROCEDURE migrival_app.sp_evento(p_operacion text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_operacion NOT IN ('INICIO_SESION','CIERRE_SESION') THEN
    RAISE EXCEPTION 'Evento de sesión inválido.';
  END IF;
  INSERT INTO migrival_app.auditoria(entidad,operacion) VALUES ('sesion',p_operacion);
END $$;

-- Solo se permite crear roles nuevos del espacio mv_*. Se prohíbe adoptar roles existentes.
CREATE OR REPLACE PROCEDURE migrival_app.sp_cuenta(
  p_usuario text, p_dni text, p_rol text, p_clave text, p_hash text, p_activo boolean)
LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp
SET password_encryption='scram-sha-256' AS $$
DECLARE existente migrival_app.cuenta; es_admin boolean;
BEGIN
  SELECT rolsuper INTO es_admin FROM pg_roles WHERE rolname=session_user;
  IF NOT coalesce(es_admin,false) THEN PERFORM migrival_app.exigir_gerencia(); END IF;
  PERFORM pg_advisory_xact_lock(702603, 1);
  IF p_usuario !~ '^mv_[a-z0-9_]{3,40}$' OR p_rol NOT IN ('TRABAJADOR','SUPERVISOR','GERENCIA')
     OR p_dni IS NULL OR p_activo IS NULL THEN
    RAISE EXCEPTION 'Cuenta, DNI, rol o estado inválido.';
  END IF;
  PERFORM 1 FROM migrival_demo.trabajador WHERE dni=p_dni AND activo FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION 'El trabajador debe existir y estar activo.'; END IF;
  SELECT * INTO existente FROM migrival_app.cuenta WHERE usuario=p_usuario FOR UPDATE;
  IF NOT FOUND THEN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=p_usuario) THEN
      RAISE EXCEPTION 'Ese nombre ya existe en PostgreSQL. Elija otro usuario.';
    END IF;
    IF p_clave IS NULL OR length(p_clave)<12 OR p_hash IS NULL OR p_hash !~ '^scrypt[$]' THEN
      RAISE EXCEPTION 'La cuenta nueva requiere una contraseña de al menos 12 caracteres.';
    END IF;
    EXECUTE format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L',
                   p_usuario,p_clave);
    EXECUTE format('GRANT migrival_cliente TO %I',p_usuario);
    INSERT INTO migrival_app.cuenta(usuario,dni,rol,clave_hash,activo)
      VALUES (p_usuario,p_dni,p_rol,p_hash,p_activo);
  ELSE
    IF (p_rol<>'GERENCIA' OR NOT p_activo) AND existente.rol='GERENCIA' AND existente.activo
       AND (SELECT count(*) FROM migrival_app.cuenta WHERE rol='GERENCIA' AND activo)<=1 THEN
      RAISE EXCEPTION 'Debe conservar al menos una cuenta activa de Gerencia.';
    END IF;
    IF existente.dni<>p_dni THEN RAISE EXCEPTION 'El DNI de una cuenta existente es inmutable.'; END IF;
    IF p_clave IS NOT NULL AND p_clave<>'' THEN
      IF length(p_clave)<12 OR p_hash IS NULL OR p_hash !~ '^scrypt[$]' THEN
        RAISE EXCEPTION 'La contraseña requiere al menos 12 caracteres.';
      END IF;
      EXECUTE format('ALTER ROLE %I PASSWORD %L',p_usuario,p_clave);
    END IF;
    UPDATE migrival_app.cuenta SET rol=p_rol,activo=p_activo,
      clave_hash=CASE WHEN p_clave IS NOT NULL AND p_clave<>'' THEN p_hash ELSE clave_hash END
      WHERE usuario=p_usuario;
  END IF;
  EXECUTE format('ALTER ROLE %I %s',p_usuario,CASE WHEN p_activo THEN 'LOGIN' ELSE 'NOLOGIN' END);
  EXECUTE format('GRANT CONNECT ON DATABASE %I TO %I',current_database(),p_usuario);
END $$;
