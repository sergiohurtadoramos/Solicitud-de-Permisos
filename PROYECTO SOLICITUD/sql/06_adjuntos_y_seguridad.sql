-- Incremento 70 -> 100. Ejecutar expresamente después del respaldo.
DO $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM migrival_app.migracion WHERE version=70) THEN
  RAISE EXCEPTION 'Instale primero la versión 70.';
 END IF;
END $$;
CREATE TABLE IF NOT EXISTS migrival_app.limite_adjunto(
 id boolean PRIMARY KEY DEFAULT true CHECK(id),
 max_bytes integer NOT NULL CHECK(max_bytes BETWEEN 1 AND 52428800),
 max_archivos integer NOT NULL CHECK(max_archivos BETWEEN 1 AND 30)
);
INSERT INTO migrival_app.limite_adjunto VALUES(true,10485760,10) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS migrival_app.adjunto(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 codigo_solicitud varchar(13) NOT NULL REFERENCES migrival_demo.solicitud_permiso(codigo_solicitud),
 nombre text NOT NULL CHECK(length(nombre) BETWEEN 1 AND 180 AND nombre !~ '[/\\[:cntrl:]]'),
 tipo varchar(5) NOT NULL CHECK(tipo IN ('pdf','doc','docx','jpg','jpeg','png')),
 tamano integer NOT NULL CHECK(tamano>0),
 contenido bytea NOT NULL,
 incorporado_en timestamptz NOT NULL DEFAULT clock_timestamp(),
 usuario text NOT NULL DEFAULT session_user REFERENCES migrival_app.cuenta(usuario),
 sha256 text NOT NULL,
 eliminado_en timestamptz,
 CHECK(tamano=octet_length(contenido)),
 CHECK(sha256=encode(pg_catalog.sha256(contenido),'hex'))
);
CREATE INDEX IF NOT EXISTS mv_adjunto_solicitud ON migrival_app.adjunto(codigo_solicitud);
-- No se copian BYTEA ni hashes de contraseña a la auditoría.
CREATE OR REPLACE FUNCTION migrival_app.tg_auditoria_adjunto() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
 INSERT INTO migrival_app.auditoria(entidad,operacion,anterior,nuevo)
 VALUES('migrival_app.adjunto',TG_OP,
 CASE WHEN TG_OP<>'INSERT' THEN jsonb_build_object('id',OLD.id,'codigo',OLD.codigo_solicitud,'nombre',OLD.nombre,
 'tipo',OLD.tipo,'tamano',OLD.tamano,'sha256',OLD.sha256,'eliminado_en',OLD.eliminado_en) END,
 jsonb_build_object('id',NEW.id,'codigo',NEW.codigo_solicitud,'nombre',NEW.nombre,
 'tipo',NEW.tipo,'tamano',NEW.tamano,'sha256',NEW.sha256,'eliminado_en',NEW.eliminado_en));
 RETURN NULL;
END $$;
DO $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_trigger WHERE tgrelid='migrival_app.adjunto'::regclass AND tgname='mv_auditoria_adjunto') THEN
 CREATE TRIGGER mv_auditoria_adjunto AFTER INSERT OR UPDATE ON migrival_app.adjunto
 FOR EACH ROW EXECUTE FUNCTION migrival_app.tg_auditoria_adjunto();
 END IF;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_adjuntos(
 p_codigo text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
 PERFORM migrival_app.identidad();
 IF NOT EXISTS(SELECT 1 FROM migrival_demo.solicitud_permiso
 WHERE codigo_solicitud=p_codigo AND migrival_app.puede_ver(dni_trabajador)) THEN
 RAISE EXCEPTION 'No tiene acceso a los documentos de esta solicitud.' USING ERRCODE='42501';
 END IF;
 OPEN p_cursor FOR SELECT id,nombre,tipo,tamano,incorporado_en,usuario,sha256
 FROM migrival_app.adjunto WHERE codigo_solicitud=p_codigo AND eliminado_en IS NULL ORDER BY id;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_limites(INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
 PERFORM migrival_app.identidad();
 OPEN p_cursor FOR SELECT max_bytes,max_archivos FROM migrival_app.limite_adjunto WHERE id;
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
 IF s.estado<>'PEN' OR EXISTS(SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=cod) THEN
 RAISE EXCEPTION 'La solicitud ya tiene decisiones.'; END IF;
 UPDATE migrival_app.adjunto SET eliminado_en=clock_timestamp() WHERE id=p_id AND eliminado_en IS NULL;
 IF NOT FOUND THEN RAISE EXCEPTION 'El adjunto cambió en otra sesión.'; END IF;
END $$;
CREATE OR REPLACE PROCEDURE migrival_app.sp_adjunto_descargar(p_id bigint,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
 PERFORM migrival_app.identidad();
 IF NOT EXISTS(SELECT 1 FROM migrival_app.adjunto a JOIN migrival_demo.solicitud_permiso s USING(codigo_solicitud)
 WHERE a.id=p_id AND a.eliminado_en IS NULL AND migrival_app.puede_ver(s.dni_trabajador)) THEN
 RAISE EXCEPTION 'Documento no disponible para su cuenta.' USING ERRCODE='42501'; END IF;
 INSERT INTO migrival_app.auditoria(entidad,operacion,nuevo)
 VALUES('migrival_app.adjunto','DESCARGA',jsonb_build_object('id',p_id));
 OPEN p_cursor FOR SELECT nombre,contenido,sha256 FROM migrival_app.adjunto WHERE id=p_id AND eliminado_en IS NULL;
END $$;
-- Consultas SQL usan tokens literales, sin interpolar el texto del usuario.
CREATE OR REPLACE FUNCTION migrival_app.coincide(p_texto text,p_buscar text) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog,pg_temp AS $$
 SELECT NOT EXISTS(SELECT 1 FROM regexp_split_to_table(lower(btrim(coalesce(p_buscar,''))),E'\\s+') palabra
 WHERE palabra<>'' AND strpos(lower(coalesce(p_texto,'')),palabra)=0)
$$;
REVOKE ALL ON ALL TABLES IN SCHEMA migrival_app FROM PUBLIC,migrival_cliente;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA migrival_app FROM PUBLIC,migrival_cliente;
REVOKE ALL ON ALL ROUTINES IN SCHEMA migrival_app FROM PUBLIC,migrival_cliente;
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT p.oid::regprocedure AS firma FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='migrival_app' AND p.prokind='p' AND p.proname LIKE 'sp_%'
 LOOP EXECUTE format('GRANT EXECUTE ON PROCEDURE %s TO migrival_cliente',r.firma); END LOOP;
END $$;
INSERT INTO migrival_app.migracion(version) VALUES(100) ON CONFLICT DO NOTHING;
