-- RC1 version 101. Incremento compatible con 100. No borra datos ni tablas.
DO $$ BEGIN
 IF current_setting('server_encoding')<>'UTF8' THEN RAISE EXCEPTION 'RC1 requiere una base UTF8. Prepare y valide una copia compatible antes de actualizar.'; END IF;
 IF NOT EXISTS(SELECT 1 FROM migrival_app.migracion WHERE version=100) THEN
 RAISE EXCEPTION 'Se requiere la migración 100 antes de RC1.'; END IF;
END $$;
CREATE TABLE IF NOT EXISTS migrival_app.anulacion(
 codigo_solicitud varchar(13) PRIMARY KEY REFERENCES migrival_demo.solicitud_permiso(codigo_solicitud),
 motivo text NOT NULL CHECK(length(btrim(motivo)) BETWEEN 1 AND 300),
 usuario text NOT NULL DEFAULT session_user REFERENCES migrival_app.cuenta(usuario),
 fecha timestamptz NOT NULL DEFAULT clock_timestamp()
);
-- Un bloqueo compartido por operación, exclusivo para cambios de acceso/supervisión.
-- Orden del bloqueo global antes de leer identidad o bloquear filas en las API.
CREATE OR REPLACE FUNCTION migrival_app.identidad() RETURNS migrival_app.cuenta
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(702603,1001);
 SELECT u.* INTO c FROM migrival_app.cuenta u JOIN migrival_demo.trabajador t ON t.dni=u.dni
 WHERE u.usuario=session_user AND u.activo AND t.activo;
 IF NOT FOUND THEN RAISE EXCEPTION 'Cuenta no habilitada para operar.' USING ERRCODE='42501'; END IF;
 RETURN c;
END $$;
CREATE OR REPLACE FUNCTION migrival_app.tg_proteger_trabajador() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(702603,1001);
 IF TG_OP='UPDATE' AND OLD.activo AND NOT NEW.activo THEN
  IF EXISTS(SELECT 1 FROM migrival_app.cuenta WHERE dni=OLD.dni AND activo) THEN
   RAISE EXCEPTION 'Desactive primero la cuenta del trabajador.'; END IF;
  IF EXISTS(SELECT 1 FROM migrival_demo.trabajador WHERE dni_supervisor=OLD.dni AND activo) THEN
   RAISE EXCEPTION 'Reasigne primero a los trabajadores activos de este supervisor.'; END IF;
 END IF;
 IF NEW.dni_supervisor IS NOT NULL AND (TG_OP='INSERT' OR NEW.dni_supervisor IS DISTINCT FROM OLD.dni_supervisor) THEN
  IF NOT EXISTS(SELECT 1 FROM migrival_app.cuenta u JOIN migrival_demo.trabajador t USING(dni)
   WHERE u.dni=NEW.dni_supervisor AND u.rol='SUPERVISOR' AND u.activo AND t.activo) THEN
   RAISE EXCEPTION 'Seleccione un supervisor con trabajador y cuenta de Supervisor activos.'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE OR REPLACE FUNCTION migrival_app.tg_proteger_cuenta() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(702603,1001);
 IF NEW.activo AND NOT EXISTS(SELECT 1 FROM migrival_demo.trabajador WHERE dni=NEW.dni AND activo) THEN
  RAISE EXCEPTION 'Una cuenta activa requiere un trabajador activo.'; END IF;
 IF TG_OP='UPDATE' THEN
  IF NEW.dni IS DISTINCT FROM OLD.dni OR NEW.usuario IS DISTINCT FROM OLD.usuario THEN
   RAISE EXCEPTION 'La identidad de la cuenta es inmutable.'; END IF;
  IF OLD.activo AND OLD.rol='GERENCIA' AND (NOT NEW.activo OR NEW.rol<>'GERENCIA')
   AND NOT EXISTS(SELECT 1 FROM migrival_app.cuenta u JOIN migrival_demo.trabajador t USING(dni)
     JOIN pg_roles p ON p.rolname=u.usuario
     WHERE u.usuario<>OLD.usuario AND u.activo AND t.activo AND u.rol='GERENCIA' AND p.rolcanlogin) THEN
   RAISE EXCEPTION 'Debe conservar al menos una cuenta habilitada de Gerencia.'; END IF;
  IF OLD.rol='SUPERVISOR' AND NEW.rol<>'SUPERVISOR'
   AND EXISTS(SELECT 1 FROM migrival_demo.trabajador WHERE dni_supervisor=OLD.dni AND activo) THEN
   RAISE EXCEPTION 'Reasigne los trabajadores antes de cambiar el rol de su supervisor.'; END IF;
 END IF;
 RETURN NEW;
END $$;
DO $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='migrival_demo.trabajador'::regclass AND tgname='mv_proteger_acceso') THEN
 CREATE TRIGGER mv_proteger_acceso BEFORE INSERT OR UPDATE ON migrival_demo.trabajador FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_proteger_trabajador(); END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='migrival_app.cuenta'::regclass AND tgname='mv_proteger_acceso') THEN
 CREATE TRIGGER mv_proteger_acceso BEFORE INSERT OR UPDATE ON migrival_app.cuenta FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_proteger_cuenta(); END IF;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_trabajador(p_accion text,p_datos jsonb)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE d text := p_datos->>'dni'; supervisor text := nullif(p_datos->>'dni_supervisor','');
        t migrival_demo.trabajador; tel text;
BEGIN
  PERFORM pg_advisory_xact_lock(702603,1001);
  PERFORM migrival_app.exigir_gerencia();
  PERFORM pg_advisory_xact_lock(702603, 2);
  IF d IS NULL OR d !~ '^[0-9]{8}$' THEN RAISE EXCEPTION 'El DNI requiere ocho dígitos.'; END IF;
  SELECT * INTO t FROM migrival_demo.trabajador WHERE dni=d FOR UPDATE;
  IF p_accion='eliminar' THEN
    IF NOT FOUND THEN RAISE EXCEPTION 'Trabajador no encontrado.'; END IF;
    IF EXISTS (SELECT 1 FROM migrival_app.cuenta WHERE dni=d) THEN
      RAISE EXCEPTION 'El trabajador tiene una cuenta. Desactívela antes de desactivar al trabajador.';
    END IF;
    DELETE FROM migrival_demo.telefono_trabajador WHERE dni=d;
    DELETE FROM migrival_demo.trabajador WHERE dni=d; -- Las FK conservan el historial.
    RETURN;
  END IF;
  IF p_accion='desactivar' THEN
    IF NOT FOUND THEN RAISE EXCEPTION 'Trabajador no encontrado.'; END IF;
    IF EXISTS (SELECT 1 FROM migrival_app.cuenta WHERE dni=d AND activo) THEN
      RAISE EXCEPTION 'Desactive primero la cuenta del trabajador.';
    END IF;
    UPDATE migrival_demo.trabajador SET activo=false WHERE dni=d;
    RETURN;
  END IF;
  IF p_accion NOT IN ('crear','modificar') THEN RAISE EXCEPTION 'Acción inválida.'; END IF;
  IF p_accion='modificar' AND t.dni IS NULL THEN RAISE EXCEPTION 'Trabajador no encontrado.'; END IF;
  IF supervisor IS NOT NULL THEN
    IF supervisor=d THEN RAISE EXCEPTION 'Un trabajador no puede supervisarse a sí mismo.'; END IF;
    PERFORM 1 FROM migrival_demo.trabajador WHERE dni=supervisor AND activo;
    IF NOT FOUND THEN RAISE EXCEPTION 'Supervisor no encontrado o inactivo.'; END IF;
    IF EXISTS (
      WITH RECURSIVE cadena AS (
        SELECT dni,dni_supervisor FROM migrival_demo.trabajador WHERE dni=supervisor
        UNION
        SELECT w.dni,w.dni_supervisor FROM migrival_demo.trabajador w JOIN cadena c ON w.dni=c.dni_supervisor
      ) SELECT 1 FROM cadena WHERE dni=d
    ) THEN RAISE EXCEPTION 'La asignación crearía un ciclo de supervisión.'; END IF;
  END IF;
  IF p_accion='crear' THEN
    INSERT INTO migrival_demo.trabajador(dni,nombres,apellido_paterno,apellido_materno,cargo,area,fecha_ingreso,dni_supervisor,activo)
    VALUES (d,btrim(p_datos->>'nombres'),btrim(p_datos->>'apellido_paterno'),btrim(p_datos->>'apellido_materno'),
            btrim(p_datos->>'cargo'),btrim(p_datos->>'area'),(p_datos->>'fecha_ingreso')::date,supervisor,coalesce((p_datos->>'activo')::boolean,true));
  ELSE
    UPDATE migrival_demo.trabajador SET nombres=btrim(p_datos->>'nombres'),
      apellido_paterno=btrim(p_datos->>'apellido_paterno'),apellido_materno=btrim(p_datos->>'apellido_materno'),
      cargo=btrim(p_datos->>'cargo'),area=btrim(p_datos->>'area'),
      fecha_ingreso=(p_datos->>'fecha_ingreso')::date,dni_supervisor=supervisor,
      activo=coalesce((p_datos->>'activo')::boolean,activo) WHERE dni=d;
  END IF;
  -- Reemplazo de teléfonos en la misma transacción de la ficha.
  DELETE FROM migrival_demo.telefono_trabajador WHERE dni=d;
  FOR tel IN SELECT DISTINCT jsonb_array_elements_text(coalesce(p_datos->'telefonos','[]'::jsonb))
  LOOP
    IF tel !~ '^[0-9]{9}$' THEN RAISE EXCEPTION 'Cada teléfono requiere nueve dígitos.'; END IF;
    INSERT INTO migrival_demo.telefono_trabajador VALUES (d,tel);
  END LOOP;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_cuenta(
  p_usuario text, p_dni text, p_rol text, p_clave text, p_hash text, p_activo boolean)
LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp
SET password_encryption='scram-sha-256' AS $$
DECLARE existente migrival_app.cuenta; es_admin boolean;
BEGIN
  PERFORM pg_advisory_xact_lock(702603,1001);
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
    IF p_clave IS NULL OR length(p_clave) NOT BETWEEN 12 AND 128 OR p_hash IS NULL OR p_hash !~ '^scrypt[$]32768[$]8[$]1[$][a-f0-9]{32}[$][a-f0-9]{64}$' THEN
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
      IF length(p_clave) NOT BETWEEN 12 AND 128 OR p_hash IS NULL OR p_hash !~ '^scrypt[$]32768[$]8[$]1[$][a-f0-9]{32}[$][a-f0-9]{64}$' THEN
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
CREATE OR REPLACE PROCEDURE migrival_app.sp_tipo(p_accion text,p_datos jsonb)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE id integer := (p_datos->>'codigo_tipo')::integer; previo migrival_demo.tipo_permiso;
BEGIN
  PERFORM pg_advisory_xact_lock(702603,1001);
  PERFORM migrival_app.exigir_gerencia();
  PERFORM pg_advisory_xact_lock(702603,3);
  SELECT * INTO previo FROM migrival_demo.tipo_permiso WHERE codigo_tipo=id FOR UPDATE;
  IF p_accion<>'crear' AND NOT FOUND THEN RAISE EXCEPTION 'Tipo de permiso no encontrado.'; END IF;
  CASE p_accion
    WHEN 'crear' THEN
      -- Respeta categorías antiguas cargadas con códigos explícitos.
      SELECT coalesce(max(codigo_tipo),0)+1 INTO id FROM migrival_demo.tipo_permiso;
      INSERT INTO migrival_demo.tipo_permiso(codigo_tipo,nombre_tipo,requiere_gerencia,descripcion,activo)
        VALUES (id,btrim(p_datos->>'nombre_tipo'),(p_datos->>'requiere_gerencia')::boolean,nullif(p_datos->>'descripcion',''),coalesce((p_datos->>'activo')::boolean,true));
      PERFORM setval(pg_get_serial_sequence('migrival_demo.tipo_permiso','codigo_tipo'),id,true);
    WHEN 'modificar' THEN
      IF previo.requiere_gerencia IS DISTINCT FROM (p_datos->>'requiere_gerencia')::boolean
         AND EXISTS (SELECT 1 FROM migrival_demo.solicitud_permiso WHERE codigo_tipo=id) THEN
        RAISE EXCEPTION 'Esta categoría ya tiene solicitudes. Cree otra para cambiar el flujo de Gerencia.';
      END IF;
      UPDATE migrival_demo.tipo_permiso SET nombre_tipo=btrim(p_datos->>'nombre_tipo'),
        descripcion=nullif(p_datos->>'descripcion',''),requiere_gerencia=(p_datos->>'requiere_gerencia')::boolean,
        activo=coalesce((p_datos->>'activo')::boolean,activo) WHERE codigo_tipo=id;
    WHEN 'desactivar' THEN UPDATE migrival_demo.tipo_permiso SET activo=false WHERE codigo_tipo=id;
    WHEN 'eliminar' THEN DELETE FROM migrival_demo.tipo_permiso WHERE codigo_tipo=id;
    ELSE RAISE EXCEPTION 'Acción inválida.';
  END CASE;
END $$;

CREATE OR REPLACE FUNCTION migrival_app.tg_anulacion() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta:=migrival_app.identidad(); s migrival_demo.solicitud_permiso;
BEGIN
 IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'La anulación registrada es inmutable.'; END IF;
 SELECT * INTO s FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=NEW.codigo_solicitud FOR UPDATE;
 IF s.codigo_solicitud IS NULL OR (s.dni_trabajador<>c.dni AND c.rol<>'GERENCIA') THEN
  RAISE EXCEPTION 'No puede anular esta solicitud.' USING ERRCODE='42501'; END IF;
 IF s.estado<>'PEN' OR EXISTS(SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=NEW.codigo_solicitud) THEN
  RAISE EXCEPTION 'Solo se anulan solicitudes pendientes sin decisiones.'; END IF;
 NEW.motivo:=btrim(NEW.motivo);NEW.usuario:=session_user;NEW.fecha:=clock_timestamp();
 RETURN NEW;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_anular(p_codigo text,p_revision integer,p_motivo text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta:=migrival_app.identidad(); s migrival_demo.solicitud_permiso;
BEGIN
 SELECT * INTO s FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=p_codigo FOR UPDATE;
 IF s.codigo_solicitud IS NULL OR (s.dni_trabajador<>c.dni AND c.rol<>'GERENCIA') THEN
  RAISE EXCEPTION 'No puede anular esta solicitud.' USING ERRCODE='42501'; END IF;
 IF EXISTS(SELECT 1 FROM migrival_app.anulacion WHERE codigo_solicitud=p_codigo) THEN
  RAISE EXCEPTION 'La solicitud ya está anulada.'; END IF;
 IF s.revision IS DISTINCT FROM p_revision THEN
  RAISE EXCEPTION 'La solicitud cambió. Actualice antes de anular.' USING ERRCODE='40001'; END IF;
 IF p_motivo IS NULL OR length(btrim(p_motivo)) NOT BETWEEN 1 AND 300 THEN
  RAISE EXCEPTION 'Escriba el motivo de anulación de 1 a 300 caracteres.'; END IF;
 INSERT INTO migrival_app.anulacion(codigo_solicitud,motivo) VALUES(p_codigo,p_motivo);
END $$;
DO $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='migrival_app.anulacion'::regclass AND tgname='mv_validar_anulacion') THEN
 CREATE TRIGGER mv_validar_anulacion BEFORE INSERT OR UPDATE OR DELETE ON migrival_app.anulacion FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_anulacion();
 CREATE TRIGGER mv_auditoria AFTER INSERT ON migrival_app.anulacion FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_auditoria(); END IF;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_solicitud(
  p_accion text,p_datos jsonb,INOUT p_codigo text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta := migrival_app.identidad();
        s migrival_demo.solicitud_permiso; tipo migrival_demo.tipo_permiso;
        v_anio integer := extract(year FROM timezone('America/Lima',current_timestamp));
        numero integer; d text := p_datos->>'dni_trabajador';
BEGIN
  IF p_accion NOT IN ('crear','modificar','eliminar') THEN RAISE EXCEPTION 'Acción inválida.'; END IF;
  IF p_accion='crear' THEN
    IF NOT migrival_app.puede_ver(d) OR (c.rol<>'GERENCIA' AND c.dni<>d) THEN
      RAISE EXCEPTION 'Solo puede registrar solicitudes propias.' USING ERRCODE='42501';
    END IF;
  ELSE
    SELECT * INTO s FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=p_codigo FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Solicitud no encontrada.'; END IF;
    IF c.dni<>s.dni_trabajador AND c.rol<>'GERENCIA' THEN
      RAISE EXCEPTION 'No puede modificar esta solicitud.' USING ERRCODE='42501';
    END IF;
    IF EXISTS(SELECT 1 FROM migrival_app.anulacion WHERE codigo_solicitud=p_codigo) THEN RAISE EXCEPTION 'La solicitud está anulada.'; END IF;
    IF s.estado<>'PEN' OR EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=p_codigo) THEN
      RAISE EXCEPTION 'Solo se modifica o elimina una solicitud pendiente sin decisiones.';
    END IF;
    IF s.revision IS DISTINCT FROM (p_datos->>'revision')::integer THEN
      RAISE EXCEPTION 'La solicitud cambió en otra sesión. Actualice el listado.' USING ERRCODE='40001';
    END IF;
    IF p_accion='eliminar' THEN
      CALL migrival_app.sp_anular(p_codigo,(p_datos->>'revision')::integer,p_datos->>'motivo_anulacion');
      RETURN;
    END IF;
    IF d IS DISTINCT FROM s.dni_trabajador THEN RAISE EXCEPTION 'El titular de la solicitud es inmutable.'; END IF;
  END IF;
  PERFORM 1 FROM migrival_demo.trabajador WHERE dni=d AND activo FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION 'El trabajador debe estar activo.'; END IF;
  SELECT * INTO tipo FROM migrival_demo.tipo_permiso
    WHERE codigo_tipo=(p_datos->>'codigo_tipo')::integer FOR SHARE;
  IF tipo.codigo_tipo IS NULL OR NOT tipo.activo THEN RAISE EXCEPTION 'Tipo de permiso no habilitado.'; END IF;
  IF p_accion='crear' THEN
    PERFORM pg_advisory_xact_lock(702603,v_anio);
    INSERT INTO migrival_app.folio(anio,ultimo)
      SELECT v_anio,coalesce(max(right(codigo_solicitud,4)::integer),0)
      FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud LIKE 'SOL-'||v_anio||'-%'
      ON CONFLICT DO NOTHING;
    UPDATE migrival_app.folio SET ultimo=greatest(ultimo,
      coalesce((SELECT max(right(codigo_solicitud,4)::integer) FROM migrival_demo.solicitud_permiso
                WHERE codigo_solicitud LIKE 'SOL-'||v_anio||'-%'),0))
      WHERE folio.anio=v_anio RETURNING ultimo INTO numero;
    IF numero>=9999 THEN RAISE EXCEPTION 'Se alcanzó el límite anual de 9999 solicitudes.'; END IF;
    numero:=numero+1;
    UPDATE migrival_app.folio SET ultimo=numero WHERE folio.anio=v_anio;
    p_codigo:='SOL-'||v_anio||'-'||lpad(numero::text,4,'0');
    INSERT INTO migrival_demo.solicitud_permiso(codigo_solicitud,fecha_solicitud,fecha_inicio,fecha_fin,
      fecha_retorno,lugar_destino,estado,asunto_motivo,hora_salida,hora_entrada,dni_trabajador,codigo_tipo)
    VALUES (p_codigo,timezone('America/Lima',current_timestamp)::date,(p_datos->>'fecha_inicio')::date,
      nullif(p_datos->>'fecha_fin','')::date,nullif(p_datos->>'fecha_retorno','')::date,
      nullif(p_datos->>'lugar_destino',''),'PEN',btrim(p_datos->>'asunto_motivo'),
      nullif(p_datos->>'hora_salida','')::time,nullif(p_datos->>'hora_entrada','')::time,d,tipo.codigo_tipo);
  ELSE
    UPDATE migrival_demo.solicitud_permiso SET fecha_inicio=(p_datos->>'fecha_inicio')::date,
      fecha_fin=nullif(p_datos->>'fecha_fin','')::date,fecha_retorno=nullif(p_datos->>'fecha_retorno','')::date,
      lugar_destino=nullif(p_datos->>'lugar_destino',''),asunto_motivo=btrim(p_datos->>'asunto_motivo'),
      hora_salida=nullif(p_datos->>'hora_salida','')::time,hora_entrada=nullif(p_datos->>'hora_entrada','')::time,
      codigo_tipo=tipo.codigo_tipo WHERE codigo_solicitud=p_codigo;
  END IF;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_decidir(
  p_codigo text,p_resultado text,p_observacion text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta := migrival_app.identidad(); s migrival_demo.solicitud_permiso;
        v_nivel text; supervisor text; gerencia boolean;
BEGIN
  SELECT * INTO s FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=p_codigo FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Solicitud no encontrada.'; END IF;
  IF EXISTS(SELECT 1 FROM migrival_app.anulacion WHERE codigo_solicitud=p_codigo) THEN RAISE EXCEPTION 'Una solicitud anulada no se autoriza.'; END IF;
  IF s.estado<>'PEN' THEN RAISE EXCEPTION 'Esta solicitud ya fue resuelta.'; END IF;
  IF c.dni=s.dni_trabajador THEN RAISE EXCEPTION 'No puede decidir sobre su propio permiso.' USING ERRCODE='42501'; END IF;
  SELECT dni_supervisor INTO supervisor FROM migrival_demo.trabajador WHERE dni=s.dni_trabajador FOR SHARE;
  SELECT requiere_gerencia INTO gerencia FROM migrival_demo.tipo_permiso WHERE codigo_tipo=s.codigo_tipo FOR SHARE;
  IF NOT EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=p_codigo) THEN
    IF c.rol<>'SUPERVISOR' OR c.dni IS DISTINCT FROM supervisor THEN
      RAISE EXCEPTION 'La primera decisión corresponde al supervisor asignado.' USING ERRCODE='42501';
    END IF;
    v_nivel:='PRI';
  ELSE
    IF NOT gerencia OR c.rol<>'GERENCIA' OR NOT EXISTS (
      SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=p_codigo AND nivel='PRI' AND resultado='Autorizado'
    ) OR EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=p_codigo AND nivel<>'PRI') THEN
      RAISE EXCEPTION 'No corresponde una decisión de Gerencia en esta solicitud.' USING ERRCODE='42501';
    END IF;
    v_nivel:='SEG';
  END IF;
  IF p_resultado NOT IN ('Autorizado','Rechazado') OR p_resultado IS NULL THEN RAISE EXCEPTION 'Decisión inválida.'; END IF;
  IF length(p_observacion)>100 THEN RAISE EXCEPTION 'La observación admite hasta 100 caracteres.'; END IF;
  INSERT INTO migrival_demo.autorizacion(codigo_solicitud,nivel,fecha_autorizacion,observacion,resultado,dni_autorizador)
    VALUES (p_codigo,v_nivel,timezone('America/Lima',current_timestamp)::date,nullif(btrim(p_observacion),''),p_resultado,c.dni);
  -- El trigger de autorización mantiene el estado dentro de esta transacción.
END $$;
CREATE OR REPLACE FUNCTION migrival_app.tg_autorizacion() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta := migrival_app.identidad(); s migrival_demo.solicitud_permiso;
        supervisor text; gerencia boolean;
BEGIN
  IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Las decisiones registradas son inmutables.'; END IF;
  SELECT * INTO s FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=NEW.codigo_solicitud FOR UPDATE;
  IF EXISTS(SELECT 1 FROM migrival_app.anulacion WHERE codigo_solicitud=NEW.codigo_solicitud) THEN RAISE EXCEPTION 'Una solicitud anulada no se autoriza.'; END IF;
  IF s.codigo_solicitud IS NULL OR s.estado<>'PEN' THEN RAISE EXCEPTION 'Solicitud no pendiente.'; END IF;
  IF NEW.dni_autorizador<>c.dni OR c.dni=s.dni_trabajador THEN
    RAISE EXCEPTION 'Responsable de autorización inválido.' USING ERRCODE='42501';
  END IF;
  SELECT dni_supervisor INTO supervisor FROM migrival_demo.trabajador WHERE dni=s.dni_trabajador;
  SELECT requiere_gerencia INTO gerencia FROM migrival_demo.tipo_permiso WHERE codigo_tipo=s.codigo_tipo;
  IF NEW.nivel='PRI' THEN
    IF c.rol<>'SUPERVISOR' OR c.dni IS DISTINCT FROM supervisor THEN
      RAISE EXCEPTION 'Solo el supervisor asignado registra el primer nivel.' USING ERRCODE='42501';
    END IF;
  ELSIF NEW.nivel='SEG' THEN
    IF c.rol<>'GERENCIA' OR NOT gerencia OR NOT EXISTS (
      SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=NEW.codigo_solicitud AND nivel='PRI' AND resultado='Autorizado'
    ) THEN RAISE EXCEPTION 'Segundo nivel no habilitado.' USING ERRCODE='42501'; END IF;
  ELSE
    RAISE EXCEPTION 'El tercer nivel requiere una regla empresarial aún no definida.';
  END IF;
  NEW.fecha_autorizacion:=timezone('America/Lima',current_timestamp)::date;
  RETURN NEW;
END $$;
CREATE OR REPLACE FUNCTION migrival_app.tg_solicitud() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE calculado text; gerencia boolean;
BEGIN
  IF TG_OP='DELETE' THEN RAISE EXCEPTION 'La eliminación física está deshabilitada. Registre una anulación.'; END IF;
  IF TG_OP='UPDATE' AND EXISTS(SELECT 1 FROM migrival_app.anulacion WHERE codigo_solicitud=OLD.codigo_solicitud) THEN
   RAISE EXCEPTION 'Una solicitud anulada conserva sus datos sin cambios.'; END IF;
  IF nullif(btrim(NEW.asunto_motivo),'') IS NULL THEN RAISE EXCEPTION 'Escriba el motivo de la solicitud.'; END IF;
  IF NEW.hora_salida IS NOT NULL AND NEW.hora_entrada IS NOT NULL
     AND coalesce(NEW.fecha_fin,NEW.fecha_inicio)=NEW.fecha_inicio AND NEW.hora_entrada<NEW.hora_salida THEN
    RAISE EXCEPTION 'Para una salida del mismo día, la entrada debe ser posterior a la salida.';
  END IF;
  IF TG_OP='INSERT' THEN
    IF NEW.estado<>'PEN' THEN RAISE EXCEPTION 'Toda solicitud nueva comienza pendiente.'; END IF;
    NEW.revision:=1;
  ELSE
    IF NEW.codigo_solicitud<>OLD.codigo_solicitud OR NEW.dni_trabajador<>OLD.dni_trabajador
       OR NEW.fecha_solicitud<>OLD.fecha_solicitud THEN RAISE EXCEPTION 'Identificación de solicitud inmutable.'; END IF;
    IF NEW.estado<>OLD.estado THEN
      IF (to_jsonb(NEW)-'estado'-'revision') IS DISTINCT FROM (to_jsonb(OLD)-'estado'-'revision') THEN
        RAISE EXCEPTION 'El cambio de estado debe ser independiente de los datos del permiso.';
      END IF;
      SELECT requiere_gerencia INTO gerencia FROM migrival_demo.tipo_permiso WHERE codigo_tipo=NEW.codigo_tipo;
      calculado:='PEN';
      IF EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=NEW.codigo_solicitud AND resultado='Rechazado') THEN
        calculado:='REC';
      ELSIF EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=NEW.codigo_solicitud AND nivel='PRI' AND resultado='Autorizado')
        AND (NOT gerencia OR EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=NEW.codigo_solicitud AND nivel='SEG' AND resultado='Autorizado')) THEN
        calculado:='AUT';
      END IF;
      IF OLD.estado<>'PEN' OR NEW.estado<>calculado THEN RAISE EXCEPTION 'Estado incompatible con las decisiones.'; END IF;
    ELSIF OLD.estado<>'PEN' OR EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=OLD.codigo_solicitud) THEN
      -- Una revisión PRI con Gerencia pendiente no actualiza el permiso.
      RAISE EXCEPTION 'Una solicitud revisada ya no admite cambios.';
    END IF;
    NEW.revision:=OLD.revision+1;
  END IF;
  RETURN NEW;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_adjunto_guardar(
 p_codigo text,p_nombre text,p_tipo text,p_contenido bytea,INOUT p_id bigint)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta:=migrival_app.identidad(); s migrival_demo.solicitud_permiso;
 lim migrival_app.limite_adjunto; cab text;
BEGIN
 SELECT * INTO s FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=p_codigo FOR UPDATE;
 IF s.codigo_solicitud IS NULL OR (s.dni_trabajador<>c.dni AND c.rol<>'GERENCIA') THEN
 RAISE EXCEPTION 'No puede modificar documentos de esta solicitud.' USING ERRCODE='42501'; END IF;
 IF EXISTS(SELECT 1 FROM migrival_app.anulacion WHERE codigo_solicitud=p_codigo) THEN RAISE EXCEPTION 'Los documentos de una solicitud anulada se conservan sin cambios.'; END IF;
 IF s.estado<>'PEN' OR EXISTS(SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=p_codigo) THEN
 RAISE EXCEPTION 'Los documentos de una solicitud revisada se conservan sin cambios.'; END IF;
 SELECT * INTO lim FROM migrival_app.limite_adjunto WHERE id FOR SHARE;
 IF octet_length(p_contenido) IS NULL OR octet_length(p_contenido) NOT BETWEEN 1 AND lim.max_bytes THEN
 RAISE EXCEPTION 'El archivo supera el tamaño permitido o está vacío.'; END IF;
 IF (SELECT count(*) FROM migrival_app.adjunto WHERE codigo_solicitud=p_codigo AND eliminado_en IS NULL)>=lim.max_archivos THEN
 RAISE EXCEPTION 'Se alcanzó el máximo de adjuntos por solicitud.'; END IF;
 IF p_nombre IS NULL OR p_nombre ~ '[/:*?"<>|]' OR p_nombre ~ '[. ]$'
 OR split_part(upper(p_nombre),'.',1) ~ '^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$'
 OR p_tipo IS NULL OR p_nombre !~* ('[.]'||p_tipo||'$') THEN
 RAISE EXCEPTION 'Nombre o formato de archivo incompatible.'; END IF;
 cab:=encode(substring(p_contenido FROM 1 FOR 8),'hex');
 IF NOT ((p_tipo='pdf' AND substring(p_contenido FROM 1 FOR 5)=decode('255044462d','hex'))
 OR (p_tipo='png' AND cab='89504e470d0a1a0a')
 OR (p_tipo IN ('jpg','jpeg') AND left(cab,6)='ffd8ff')
 OR (p_tipo='doc' AND cab='d0cf11e0a1b11ae1')
 OR (p_tipo='docx' AND left(cab,8)='504b0304')) THEN
 RAISE EXCEPTION 'El contenido no corresponde al formato declarado.'; END IF;
 INSERT INTO migrival_app.adjunto(codigo_solicitud,nombre,tipo,tamano,contenido,sha256)
 VALUES(p_codigo,p_nombre,p_tipo,octet_length(p_contenido),p_contenido,encode(pg_catalog.sha256(p_contenido),'hex'))
 RETURNING id INTO p_id;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_adjunto_eliminar(p_id bigint)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta:=migrival_app.identidad(); s migrival_demo.solicitud_permiso; cod text;
BEGIN
 SELECT codigo_solicitud INTO cod FROM migrival_app.adjunto WHERE id=p_id AND eliminado_en IS NULL;
 SELECT * INTO s FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=cod FOR UPDATE;
 IF s.codigo_solicitud IS NULL OR (s.dni_trabajador<>c.dni AND c.rol<>'GERENCIA') THEN
 RAISE EXCEPTION 'Documento no disponible para esta operación.' USING ERRCODE='42501'; END IF;
 IF EXISTS(SELECT 1 FROM migrival_app.anulacion WHERE codigo_solicitud=cod) THEN RAISE EXCEPTION 'Los documentos de una solicitud anulada se conservan sin cambios.'; END IF;
 IF s.estado<>'PEN' OR EXISTS(SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=cod) THEN
 RAISE EXCEPTION 'La solicitud ya tiene decisiones.'; END IF;
 UPDATE migrival_app.adjunto SET eliminado_en=clock_timestamp() WHERE id=p_id AND eliminado_en IS NULL;
 IF NOT FOUND THEN RAISE EXCEPTION 'El adjunto cambió en otra sesión.'; END IF;
END $$;

CREATE OR REPLACE FUNCTION migrival_app.normalizar_busqueda(p_texto text) RETURNS text
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog,pg_temp AS $$
 SELECT translate(normalize(lower(coalesce(p_texto,'')),NFC),'áéíóúüñàèìòùâêîôûäëïöÿç','aeiouunaeiouaeiouaeioyc'::text)
$$;
CREATE OR REPLACE FUNCTION migrival_app.coincide(p_texto text,p_buscar text) RETURNS boolean
LANGUAGE sql IMMUTABLE SECURITY DEFINER SET search_path=pg_catalog,migrival_app,pg_temp AS $$
 SELECT NOT EXISTS(SELECT 1 FROM regexp_split_to_table(migrival_app.normalizar_busqueda(btrim(coalesce(p_buscar,''))),E'\\s+') palabra
 WHERE palabra<>'' AND strpos(migrival_app.normalizar_busqueda(p_texto),palabra)=0)
$$;
CREATE OR REPLACE VIEW migrival_app.v_solicitud AS
SELECT s.*, concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS trabajador,
t.area,t.cargo,t.dni_supervisor,p.nombre_tipo,p.requiere_gerencia,
EXISTS(SELECT 1 FROM migrival_demo.autorizacion a WHERE a.codigo_solicitud=s.codigo_solicitud) AS revisada,
CASE WHEN NOT EXISTS (SELECT 1 FROM migrival_demo.autorizacion a WHERE a.codigo_solicitud=s.codigo_solicitud)
     THEN 'Primer nivel'
     WHEN p.requiere_gerencia AND EXISTS (SELECT 1 FROM migrival_demo.autorizacion a WHERE a.codigo_solicitud=s.codigo_solicitud AND a.nivel='PRI' AND a.resultado='Autorizado')
     AND NOT EXISTS (SELECT 1 FROM migrival_demo.autorizacion a WHERE a.codigo_solicitud=s.codigo_solicitud AND a.nivel='SEG')
     THEN 'Gerencia (segundo nivel)' ELSE 'Revisar historial' END AS siguiente_nivel,
EXISTS(SELECT 1 FROM migrival_app.anulacion a WHERE a.codigo_solicitud=s.codigo_solicitud) AS anulada,
(SELECT a.motivo FROM migrival_app.anulacion a WHERE a.codigo_solicitud=s.codigo_solicitud) AS motivo_anulacion,
(SELECT a.usuario FROM migrival_app.anulacion a WHERE a.codigo_solicitud=s.codigo_solicitud) AS anulada_por,
(SELECT a.fecha FROM migrival_app.anulacion a WHERE a.codigo_solicitud=s.codigo_solicitud) AS anulada_en
FROM migrival_demo.solicitud_permiso s
JOIN migrival_demo.trabajador t ON t.dni=s.dni_trabajador
JOIN migrival_demo.tipo_permiso p ON p.codigo_tipo=s.codigo_tipo;

-- 01. Solicitudes pendientes. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_01(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT codigo_solicitud,trabajador,nombre_tipo,fecha_solicitud,fecha_inicio,siguiente_nivel FROM datos WHERE estado='PEN' ORDER BY fecha_solicitud,codigo_solicitud;
END $$;

-- 02. Permisos por trabajador. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_02(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT t.dni,concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS trabajador,count(s.codigo_solicitud) AS total,
count(s.codigo_solicitud) FILTER(WHERE s.estado='PEN') AS pendientes,
count(s.codigo_solicitud) FILTER(WHERE s.estado='AUT') AS autorizadas,
count(s.codigo_solicitud) FILTER(WHERE s.estado='REC') AS rechazadas
FROM migrival_demo.trabajador t LEFT JOIN datos s ON s.dni_trabajador=t.dni
WHERE migrival_app.puede_ver(t.dni)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',t.dni,t.nombres,t.apellido_paterno,t.apellido_materno),p_buscar) OR EXISTS(SELECT 1 FROM datos s WHERE s.dni_trabajador=t.dni))
GROUP BY t.dni ORDER BY total DESC,t.dni;
END $$;

-- 03. Solicitudes por tipo de permiso. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_03(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT p.codigo_tipo,p.nombre_tipo,count(s.codigo_solicitud) AS total,
count(s.codigo_solicitud) FILTER(WHERE s.estado='PEN') AS pendientes,
count(s.codigo_solicitud) FILTER(WHERE s.estado='AUT') AS autorizadas,
count(s.codigo_solicitud) FILTER(WHERE s.estado='REC') AS rechazadas
FROM migrival_demo.tipo_permiso p LEFT JOIN datos s ON s.codigo_tipo=p.codigo_tipo
GROUP BY p.codigo_tipo ORDER BY p.codigo_tipo;
END $$;

-- 04. Solicitudes rechazadas. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_04(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT s.codigo_solicitud,s.trabajador,s.nombre_tipo,s.fecha_solicitud,
a.resultado AS decision_primer_nivel, a2.resultado AS decision_gerencia
FROM datos s LEFT JOIN migrival_demo.autorizacion a ON a.codigo_solicitud=s.codigo_solicitud AND a.nivel='PRI'
LEFT JOIN migrival_demo.autorizacion a2 ON a2.codigo_solicitud=s.codigo_solicitud AND a2.nivel='SEG'
WHERE s.estado='REC' ORDER BY s.fecha_solicitud,s.codigo_solicitud;
END $$;

-- 05. Autorizaciones pendientes por nivel. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_05(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT siguiente_nivel,count(*) AS solicitudes_pendientes,min(fecha_solicitud) AS solicitud_mas_antigua
FROM datos WHERE estado='PEN' GROUP BY siguiente_nivel ORDER BY siguiente_nivel;
END $$;

-- 06. Solicitudes autorizadas. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_06(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT s.codigo_solicitud,s.trabajador,s.nombre_tipo,s.fecha_inicio,s.fecha_fin,count(a.nivel) AS niveles_registrados
FROM datos s LEFT JOIN migrival_demo.autorizacion a USING(codigo_solicitud) WHERE s.estado='AUT'
GROUP BY s.codigo_solicitud,s.trabajador,s.nombre_tipo,s.fecha_inicio,s.fecha_fin ORDER BY s.codigo_solicitud;
END $$;

-- 07. Autorizaciones por responsable. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_07(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT t.dni,concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS responsable,t.cargo,
count(*) AS total_decisiones,count(*) FILTER(WHERE a.resultado='Autorizado') AS aprobaciones,
count(*) FILTER(WHERE a.resultado='Rechazado') AS rechazos
FROM migrival_demo.autorizacion a JOIN datos s USING(codigo_solicitud)
JOIN migrival_demo.trabajador t ON t.dni=a.dni_autorizador
GROUP BY t.dni ORDER BY total_decisiones DESC,t.dni;
END $$;

-- 08. Solicitudes por área. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_08(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT area,count(*) AS total_solicitudes,count(*) FILTER(WHERE estado='PEN') AS pendientes,
count(*) FILTER(WHERE estado='AUT') AS autorizadas,count(*) FILTER(WHERE estado='REC') AS rechazadas
FROM datos GROUP BY area ORDER BY total_solicitudes DESC,area;
END $$;

-- 09. Solicitudes por mes. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_09(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT to_char(date_trunc('month',fecha_solicitud),'YYYY-MM') AS mes,count(*) AS total_solicitudes,
count(*) FILTER(WHERE estado='PEN') AS pendientes,count(*) FILTER(WHERE estado='AUT') AS autorizadas,
count(*) FILTER(WHERE estado='REC') AS rechazadas FROM datos GROUP BY date_trunc('month',fecha_solicitud)
ORDER BY date_trunc('month',fecha_solicitud);
END $$;

-- 10. Historial de autorizaciones. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_10(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar)))
  SELECT a.codigo_solicitud,s.estado,a.nivel,a.resultado,a.fecha_autorizacion,
concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS responsable,a.observacion
FROM migrival_demo.autorizacion a JOIN datos s USING(codigo_solicitud)
JOIN migrival_demo.trabajador t ON t.dni=a.dni_autorizador
ORDER BY a.codigo_solicitud,a.nivel;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_consultar(
  p_seccion text,p_buscar text,p_estado text,p_desde date,p_hasta date,p_offset integer,
  INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta := migrival_app.identidad();
BEGIN
  IF p_offset<0 OR p_offset IS NULL THEN RAISE EXCEPTION 'Página inválida.'; END IF;
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'Revise el intervalo de fechas.'; END IF;
  CASE p_seccion
    WHEN 'solicitudes', 'solicitudes_anuladas', 'solicitudes_todas' THEN
      OPEN p_cursor FOR SELECT s.* FROM migrival_app.v_solicitud s
      WHERE migrival_app.puede_ver(s.dni_trabajador)
        AND (p_seccion='solicitudes_todas' OR s.anulada=(p_seccion='solicitudes_anuladas'))
        AND (p_estado='' OR s.estado=p_estado)
        AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar))
        AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
        AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
      ORDER BY s.fecha_solicitud DESC,s.codigo_solicitud DESC LIMIT 200 OFFSET p_offset;
    WHEN 'autorizaciones' THEN
      OPEN p_cursor FOR SELECT s.* FROM migrival_app.v_solicitud s WHERE NOT s.anulada AND s.estado='PEN'
      AND ((c.rol='SUPERVISOR' AND s.dni_supervisor=c.dni AND NOT s.revisada)
        OR (c.rol='GERENCIA' AND s.siguiente_nivel='Gerencia (segundo nivel)'))
      AND s.dni_trabajador<>c.dni
      AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.trabajador,s.dni_trabajador),p_buscar))
      ORDER BY s.fecha_solicitud,s.codigo_solicitud LIMIT 200 OFFSET p_offset;
    WHEN 'historial' THEN
      OPEN p_cursor FOR SELECT a.*,concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS responsable
      FROM migrival_demo.autorizacion a JOIN migrival_demo.trabajador t ON t.dni=a.dni_autorizador
      JOIN migrival_demo.solicitud_permiso s USING(codigo_solicitud)
      WHERE s.codigo_solicitud=p_buscar AND migrival_app.puede_ver(s.dni_trabajador)
      ORDER BY a.fecha_autorizacion,a.nivel;
    WHEN 'trabajadores' THEN
      OPEN p_cursor FOR SELECT t.*,
        coalesce((SELECT string_agg(telefono,', ' ORDER BY telefono) FROM migrival_demo.telefono_trabajador WHERE dni=t.dni),'') AS telefonos
      FROM migrival_demo.trabajador t WHERE migrival_app.puede_ver(t.dni)
      AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',t.dni,t.nombres,t.apellido_paterno,t.apellido_materno,t.area),p_buscar))
      ORDER BY t.apellido_paterno,t.apellido_materno,t.dni LIMIT 200 OFFSET p_offset;
    WHEN 'tipos' THEN
      OPEN p_cursor FOR SELECT * FROM migrival_demo.tipo_permiso
      WHERE p_buscar='' OR migrival_app.coincide(nombre_tipo,p_buscar) ORDER BY codigo_tipo LIMIT 200 OFFSET p_offset;
    WHEN 'catalogo_trabajadores' THEN
      OPEN p_cursor FOR SELECT dni,concat_ws(' ',nombres,apellido_paterno,apellido_materno) AS nombre,area,activo
      FROM migrival_demo.trabajador
      WHERE (c.rol='GERENCIA' OR dni=c.dni)
      AND migrival_app.coincide(concat_ws(' ',dni,nombres,apellido_paterno,apellido_materno,area),p_buscar)
      ORDER BY nombre,dni LIMIT 200 OFFSET p_offset;
    WHEN 'supervisores' THEN
      PERFORM migrival_app.exigir_gerencia();
      OPEN p_cursor FOR SELECT dni,concat_ws(' ',nombres,apellido_paterno,apellido_materno) AS nombre,area
      FROM migrival_demo.trabajador WHERE activo
      AND EXISTS(SELECT 1 FROM migrival_app.cuenta u WHERE u.dni=trabajador.dni AND u.rol='SUPERVISOR' AND u.activo)
      AND migrival_app.coincide(concat_ws(' ',dni,nombres,apellido_paterno,apellido_materno,area),p_buscar)
      ORDER BY nombre,dni LIMIT 200 OFFSET p_offset;
    WHEN 'catalogo_tipos' THEN
      OPEN p_cursor FOR SELECT * FROM migrival_demo.tipo_permiso WHERE activo ORDER BY nombre_tipo;
    WHEN 'resumen' THEN
      OPEN p_cursor FOR SELECT
        (SELECT count(*) FROM migrival_demo.trabajador WHERE migrival_app.puede_ver(dni)) AS trabajadores,
        count(*) FILTER(WHERE NOT anulada) AS solicitudes,count(*) FILTER(WHERE anulada) AS anuladas,count(*) FILTER(WHERE NOT anulada AND estado='PEN') AS pendientes,
        count(*) FILTER(WHERE estado='AUT') AS autorizadas,count(*) FILTER(WHERE estado='REC') AS rechazadas
      FROM migrival_app.v_solicitud WHERE migrival_app.puede_ver(dni_trabajador);
    WHEN 'cuentas' THEN
      PERFORM migrival_app.exigir_gerencia();
      OPEN p_cursor FOR SELECT u.usuario,u.dni,u.rol,u.activo,
      concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS trabajador
      FROM migrival_app.cuenta u JOIN migrival_demo.trabajador t USING(dni)
      WHERE migrival_app.coincide(concat_ws(' ',u.usuario,u.dni,u.rol,t.nombres,t.apellido_paterno,t.apellido_materno),p_buscar)
      ORDER BY u.usuario LIMIT 200 OFFSET p_offset;
    WHEN 'auditoria' THEN
      PERFORM migrival_app.exigir_gerencia();
      OPEN p_cursor FOR SELECT id,fecha,usuario,entidad,operacion,anterior,nuevo
      FROM migrival_app.auditoria
      WHERE migrival_app.coincide(concat_ws(' ',id,usuario,entidad,operacion),p_buscar)
      ORDER BY id DESC LIMIT 200 OFFSET p_offset;
    ELSE RAISE EXCEPTION 'Consulta no disponible.';
  END CASE;
END $$;

CREATE OR REPLACE PROCEDURE migrival_app.sp_diagnostico(INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.exigir_gerencia();
  OPEN p_cursor FOR
  SELECT 'Conexión'::text AS elemento,'Disponible'::text AS valor
  UNION ALL SELECT 'Servidor',coalesce(inet_server_addr()::text,'local')||':'||inet_server_port()
  UNION ALL SELECT 'Base',current_database()
  UNION ALL SELECT 'Esquema','migrival_demo'
  UNION ALL SELECT 'PostgreSQL',current_setting('server_version')
  UNION ALL SELECT 'trabajador',count(*)::text FROM migrival_demo.trabajador
  UNION ALL SELECT 'telefono_trabajador',count(*)::text FROM migrival_demo.telefono_trabajador
  UNION ALL SELECT 'tipo_permiso',count(*)::text FROM migrival_demo.tipo_permiso
  UNION ALL SELECT 'solicitud_permiso',count(*)::text FROM migrival_demo.solicitud_permiso
  UNION ALL SELECT 'autorizacion',count(*)::text FROM migrival_demo.autorizacion
  UNION ALL SELECT 'Adjuntos activos',count(*)::text FROM migrival_app.adjunto WHERE eliminado_en IS NULL
  UNION ALL SELECT 'Solicitudes anuladas',count(*)::text FROM migrival_app.anulacion
  UNION ALL SELECT 'Migración',max(version)::text FROM migrival_app.migracion
  UNION ALL SELECT 'Procedimientos',count(*)::text FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
    WHERE n.nspname='migrival_app' AND p.prokind='p'
  UNION ALL SELECT 'Triggers del módulo',count(*)::text FROM pg_trigger t JOIN pg_proc p ON p.oid=t.tgfoid
    JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='migrival_app' AND NOT t.tgisinternal;
END $$;

REVOKE ALL ON ALL TABLES IN SCHEMA migrival_app FROM PUBLIC,migrival_cliente;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA migrival_app FROM PUBLIC,migrival_cliente;
REVOKE ALL ON ALL ROUTINES IN SCHEMA migrival_app FROM PUBLIC,migrival_cliente;
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT p.oid::regprocedure AS firma FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='migrival_app' AND p.prokind='p' AND p.proname LIKE 'sp_%'
 LOOP EXECUTE format('GRANT EXECUTE ON PROCEDURE %s TO migrival_cliente',r.firma); END LOOP;
END $$;
INSERT INTO migrival_app.migracion(version) VALUES(101) ON CONFLICT DO NOTHING;
