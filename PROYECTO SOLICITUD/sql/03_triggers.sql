CREATE OR REPLACE FUNCTION migrival_app.tg_validar_ficha() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  IF TG_TABLE_NAME='trabajador' THEN
    IF nullif(btrim(NEW.nombres),'') IS NULL OR nullif(btrim(NEW.apellido_paterno),'') IS NULL
       OR nullif(btrim(NEW.apellido_materno),'') IS NULL OR nullif(btrim(NEW.cargo),'') IS NULL
       OR nullif(btrim(NEW.area),'') IS NULL THEN RAISE EXCEPTION 'Complete nombres, apellidos, cargo y área.'; END IF;
    IF TG_OP='UPDATE' AND NEW.dni<>OLD.dni THEN RAISE EXCEPTION 'El DNI es inmutable.'; END IF;
  ELSE
    IF nullif(btrim(NEW.nombre_tipo),'') IS NULL THEN RAISE EXCEPTION 'Escriba el nombre del tipo de permiso.'; END IF;
  END IF;
  RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION migrival_app.tg_solicitud() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE calculado text; gerencia boolean;
BEGIN
  IF TG_OP='DELETE' THEN
    IF OLD.estado<>'PEN' OR EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=OLD.codigo_solicitud) THEN
      RAISE EXCEPTION 'El historial resuelto o revisado debe conservarse.';
    END IF;
    RETURN OLD;
  END IF;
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

CREATE OR REPLACE FUNCTION migrival_app.tg_autorizacion() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta := migrival_app.identidad(); s migrival_demo.solicitud_permiso;
        supervisor text; gerencia boolean;
BEGIN
  IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Las decisiones registradas son inmutables.'; END IF;
  SELECT * INTO s FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=NEW.codigo_solicitud FOR UPDATE;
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

CREATE OR REPLACE FUNCTION migrival_app.tg_estado() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE res text := 'PEN'; gerencia boolean;
BEGIN
  SELECT p.requiere_gerencia INTO gerencia FROM migrival_demo.solicitud_permiso s
    JOIN migrival_demo.tipo_permiso p USING(codigo_tipo) WHERE s.codigo_solicitud=NEW.codigo_solicitud;
  IF NEW.resultado='Rechazado' THEN res:='REC';
  ELSIF NEW.nivel='SEG' OR (NEW.nivel='PRI' AND NOT gerencia) THEN res:='AUT';
  END IF;
  UPDATE migrival_demo.solicitud_permiso SET estado=res
    WHERE codigo_solicitud=NEW.codigo_solicitud AND estado<>res;
  RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION migrival_app.tg_auditoria() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  INSERT INTO migrival_app.auditoria(entidad,operacion,anterior,nuevo)
  VALUES (TG_TABLE_SCHEMA||'.'||TG_TABLE_NAME,TG_OP,
    CASE WHEN TG_OP<>'INSERT' THEN to_jsonb(OLD)-'clave_hash' END,
    CASE WHEN TG_OP<>'DELETE' THEN to_jsonb(NEW)-'clave_hash' END);
  RETURN NULL;
END $$;

-- Los triggers se añaden sin reescribir filas históricas ni sus estados.
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['trabajador','tipo_permiso'] LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid=format('migrival_demo.%I',t)::regclass AND tgname='mv_validar_ficha') THEN
      EXECUTE format('CREATE TRIGGER mv_validar_ficha BEFORE INSERT OR UPDATE ON migrival_demo.%I FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_validar_ficha()',t);
    END IF;
  END LOOP;
  IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid='migrival_demo.solicitud_permiso'::regclass AND tgname='mv_validar_solicitud') THEN
    CREATE TRIGGER mv_validar_solicitud BEFORE INSERT OR UPDATE OR DELETE ON migrival_demo.solicitud_permiso
      FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_solicitud();
    CREATE TRIGGER mv_validar_autorizacion BEFORE INSERT OR UPDATE OR DELETE ON migrival_demo.autorizacion
      FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_autorizacion();
    CREATE TRIGGER mv_actualizar_estado AFTER INSERT ON migrival_demo.autorizacion
      FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_estado();
  END IF;
  FOREACH t IN ARRAY ARRAY['trabajador','telefono_trabajador','tipo_permiso','solicitud_permiso','autorizacion'] LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid=format('migrival_demo.%I',t)::regclass AND tgname='mv_auditoria') THEN
      EXECUTE format('CREATE TRIGGER mv_auditoria AFTER INSERT OR UPDATE OR DELETE ON migrival_demo.%I FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_auditoria()',t);
    END IF;
  END LOOP;
  IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid='migrival_app.cuenta'::regclass AND tgname='mv_auditoria') THEN
    CREATE TRIGGER mv_auditoria AFTER INSERT OR UPDATE ON migrival_app.cuenta
      FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_auditoria();
  END IF;
END $$;
