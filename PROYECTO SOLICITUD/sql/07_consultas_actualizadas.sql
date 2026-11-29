CREATE OR REPLACE PROCEDURE migrival_app.sp_consultar(
  p_seccion text,p_buscar text,p_estado text,p_desde date,p_hasta date,p_offset integer,
  INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE c migrival_app.cuenta := migrival_app.identidad();
BEGIN
  IF p_offset<0 OR p_offset IS NULL THEN RAISE EXCEPTION 'Página inválida.'; END IF;
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'Revise el intervalo de fechas.'; END IF;
  CASE p_seccion
    WHEN 'solicitudes' THEN
      OPEN p_cursor FOR SELECT s.* FROM migrival_app.v_solicitud s
      WHERE migrival_app.puede_ver(s.dni_trabajador)
        AND (p_estado='' OR s.estado=p_estado)
        AND (p_buscar='' OR migrival_app.coincide(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area),p_buscar))
        AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
        AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
      ORDER BY s.fecha_solicitud DESC,s.codigo_solicitud DESC LIMIT 200 OFFSET p_offset;
    WHEN 'autorizaciones' THEN
      OPEN p_cursor FOR SELECT s.* FROM migrival_app.v_solicitud s WHERE s.estado='PEN'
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
      AND migrival_app.coincide(concat_ws(' ',dni,nombres,apellido_paterno,apellido_materno,area),p_buscar)
      ORDER BY nombre,dni LIMIT 200 OFFSET p_offset;
    WHEN 'catalogo_tipos' THEN
      OPEN p_cursor FOR SELECT * FROM migrival_demo.tipo_permiso WHERE activo ORDER BY nombre_tipo;
    WHEN 'resumen' THEN
      OPEN p_cursor FOR SELECT
        (SELECT count(*) FROM migrival_demo.trabajador WHERE migrival_app.puede_ver(dni)) AS trabajadores,
        count(*) AS solicitudes,count(*) FILTER(WHERE estado='PEN') AS pendientes,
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
  UNION ALL SELECT 'Migración',max(version)::text FROM migrival_app.migracion
  UNION ALL SELECT 'Procedimientos',count(*)::text FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
    WHERE n.nspname='migrival_app' AND p.prokind='p'
  UNION ALL SELECT 'Triggers del módulo',count(*)::text FROM pg_trigger t JOIN pg_proc p ON p.oid=t.tgfoid
    JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='migrival_app' AND NOT t.tgisinternal;
END $$;
