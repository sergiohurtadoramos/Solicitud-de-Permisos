CREATE OR REPLACE VIEW migrival_app.v_solicitud AS
SELECT s.*, concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS trabajador,
t.area,t.cargo,t.dni_supervisor,p.nombre_tipo,p.requiere_gerencia,
EXISTS(SELECT 1 FROM migrival_demo.autorizacion a WHERE a.codigo_solicitud=s.codigo_solicitud) AS revisada,
CASE WHEN NOT EXISTS (SELECT 1 FROM migrival_demo.autorizacion a WHERE a.codigo_solicitud=s.codigo_solicitud)
     THEN 'Primer nivel'
     WHEN p.requiere_gerencia AND EXISTS (SELECT 1 FROM migrival_demo.autorizacion a WHERE a.codigo_solicitud=s.codigo_solicitud AND a.nivel='PRI' AND a.resultado='Autorizado')
     AND NOT EXISTS (SELECT 1 FROM migrival_demo.autorizacion a WHERE a.codigo_solicitud=s.codigo_solicitud AND a.nivel='SEG')
     THEN 'Gerencia (segundo nivel)' ELSE 'Revisar historial' END AS siguiente_nivel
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
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
  SELECT codigo_solicitud,trabajador,nombre_tipo,fecha_solicitud,fecha_inicio,siguiente_nivel FROM datos WHERE estado='PEN' ORDER BY fecha_solicitud,codigo_solicitud;
END $$;

-- 02. Permisos por trabajador. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_02(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
  SELECT t.dni,concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS trabajador,count(s.codigo_solicitud) AS total,
count(s.codigo_solicitud) FILTER(WHERE s.estado='PEN') AS pendientes,
count(s.codigo_solicitud) FILTER(WHERE s.estado='AUT') AS autorizadas,
count(s.codigo_solicitud) FILTER(WHERE s.estado='REC') AS rechazadas
FROM migrival_demo.trabajador t LEFT JOIN datos s ON s.dni_trabajador=t.dni
WHERE migrival_app.puede_ver(t.dni)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',t.dni,t.nombres,t.apellido_paterno,t.apellido_materno)),lower(p_buscar))>0)
GROUP BY t.dni ORDER BY total DESC,t.dni;
END $$;

-- 03. Solicitudes por tipo de permiso. datos incorpora los JOIN originales de solicitud, trabajador y tipo.
CREATE OR REPLACE PROCEDURE migrival_app.sp_reporte_03(
p_desde date,p_hasta date,p_buscar text,INOUT p_cursor refcursor)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
BEGIN
  PERFORM migrival_app.identidad();
  IF p_desde>p_hasta THEN RAISE EXCEPTION 'El inicio del filtro debe ser anterior al fin.'; END IF;
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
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
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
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
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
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
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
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
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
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
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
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
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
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
  OPEN p_cursor FOR WITH datos AS (SELECT s.* FROM migrival_app.v_solicitud s WHERE migrival_app.puede_ver(s.dni_trabajador)
AND (p_desde IS NULL OR s.fecha_solicitud>=p_desde)
AND (p_hasta IS NULL OR s.fecha_solicitud<=p_hasta)
AND (p_buscar='' OR strpos(lower(concat_ws(' ',s.codigo_solicitud,s.dni_trabajador,s.trabajador,s.nombre_tipo,s.area)),lower(p_buscar))>0))
  SELECT a.codigo_solicitud,s.estado,a.nivel,a.resultado,a.fecha_autorizacion,
concat_ws(' ',t.nombres,t.apellido_paterno,t.apellido_materno) AS responsable,a.observacion
FROM migrival_demo.autorizacion a JOIN datos s USING(codigo_solicitud)
JOIN migrival_demo.trabajador t ON t.dni=a.dni_autorizador
ORDER BY a.codigo_solicitud,a.nivel;
END $$;
