CREATE OR REPLACE PROCEDURE migrival_app.sp_trabajador(p_accion text,p_datos jsonb)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE d text := p_datos->>'dni'; supervisor text := nullif(p_datos->>'dni_supervisor','');
        t migrival_demo.trabajador; tel text;
BEGIN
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
    INSERT INTO migrival_demo.trabajador(dni,nombres,apellido_paterno,apellido_materno,cargo,area,fecha_ingreso,dni_supervisor)
    VALUES (d,btrim(p_datos->>'nombres'),btrim(p_datos->>'apellido_paterno'),btrim(p_datos->>'apellido_materno'),
            btrim(p_datos->>'cargo'),btrim(p_datos->>'area'),(p_datos->>'fecha_ingreso')::date,supervisor);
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

CREATE OR REPLACE PROCEDURE migrival_app.sp_tipo(p_accion text,p_datos jsonb)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,migrival_app,migrival_demo,pg_temp AS $$
DECLARE id integer := (p_datos->>'codigo_tipo')::integer; previo migrival_demo.tipo_permiso;
BEGIN
  PERFORM migrival_app.exigir_gerencia();
  PERFORM pg_advisory_xact_lock(702603,3);
  SELECT * INTO previo FROM migrival_demo.tipo_permiso WHERE codigo_tipo=id FOR UPDATE;
  IF p_accion<>'crear' AND NOT FOUND THEN RAISE EXCEPTION 'Tipo de permiso no encontrado.'; END IF;
  CASE p_accion
    WHEN 'crear' THEN
      -- Respeta categorías antiguas cargadas con códigos explícitos.
      SELECT coalesce(max(codigo_tipo),0)+1 INTO id FROM migrival_demo.tipo_permiso;
      INSERT INTO migrival_demo.tipo_permiso(codigo_tipo,nombre_tipo,requiere_gerencia,descripcion)
        VALUES (id,btrim(p_datos->>'nombre_tipo'),(p_datos->>'requiere_gerencia')::boolean,nullif(p_datos->>'descripcion',''));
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
    IF s.estado<>'PEN' OR EXISTS (SELECT 1 FROM migrival_demo.autorizacion WHERE codigo_solicitud=p_codigo) THEN
      RAISE EXCEPTION 'Solo se modifica o elimina una solicitud pendiente sin decisiones.';
    END IF;
    IF s.revision IS DISTINCT FROM (p_datos->>'revision')::integer THEN
      RAISE EXCEPTION 'La solicitud cambió en otra sesión. Actualice el listado.' USING ERRCODE='40001';
    END IF;
    IF p_accion='eliminar' THEN
      DELETE FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=p_codigo;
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
