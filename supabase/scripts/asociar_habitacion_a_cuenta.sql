-- =============================================================================
-- Asociar el módulo de habitación (puerta y PIR) a una cuenta
-- Ejecutar a mano en el SQL Editor de Supabase (rol postgres / service_role).
-- No forma parte de las migraciones y no se ejecuta solo.
-- =============================================================================
-- Qué deja listo:
--   1. cuna-habitacion-01 registrado y activo, del producto de la cuna, con el
--      SHA-256 del HABITACION_TOKEN de la Pico (ingesta de eventos puerta y
--      movimiento_habitacion).
--   2. La cuenta como dueña activa (la web activa los sensores, ve los eventos
--      y las fotos; el puente de la cámara sube las fotos con esta cuenta).
--   3. Un bebé vigente en el módulo (sin bebé, los eventos se descartan).
--   4. Los mismos chats de Telegram que la cuenta ya tiene vinculados en sus
--      otros módulos (sin destinatario, el evento no genera aviso).
--
-- Requiere la migración 20261118000600_habitacion.sql (tabla public.fotos y
-- almacén fotos-habitacion). El script lo comprueba antes de tocar nada.
-- Es idempotente: se puede ejecutar más de una vez.
--
-- AJUSTA SOLO ESTO:
--   v_correo   cuenta que será dueña (debe existir ya en Authentication > Users)
--   v_modulo   id del módulo (el mismo HABITACION_DEVICE_ID del firmware)
--   v_producto producto de la cuna. DEBE ser el mismo ORDENES_PRODUCTO_ID del
--              secrets.py de la Pico: si no, la Pico nunca recibe la orden de
--              activar los sensores (tomar_orden_modulo filtra por producto).
--   v_token    SHA-256 (64 hex) del HABITACION_TOKEN de la Pico. Se escribe
--              siempre: el token anterior, si lo había, deja de servir.
-- =============================================================================

do $$
declare
    v_correo   constant text := 'aura@gmail.com';
    v_modulo   constant text := 'cuna-habitacion-01';
    v_producto constant text := 'cuna-01';
    v_token    constant text := 'ca86fa96e5ce3e59c455b025f2db2cef2af8dcdfc63cefe6ce2b899985e04696';

    v_usuario uuid;
    v_bebe uuid;
    v_n int;
    v_chats int;
begin
    -- 0. Requisitos: la migración de habitación debe estar aplicada.
    if to_regclass('public.fotos') is null
        or to_regprocedure('public.ingestar_habitacion(uuid, text, text, text, timestamp with time zone, timestamp with time zone, jsonb)') is null
        or to_regprocedure('public.registrar_foto(uuid, text)') is null
        or not exists (select 1 from storage.buckets where id = 'fotos-habitacion') then
        raise exception 'Falta la migración 20261118000600_habitacion.sql (tabla fotos, funciones o almacén fotos-habitacion).';
    end if;
    if not cuna_private.comando_de_modulo('room_monitor_set', v_modulo) then
        raise exception 'El servidor no acepta room_monitor_set para %: revisa la migración de habitación.', v_modulo;
    end if;
    if v_token !~ '^[0-9a-f]{64}$' then
        raise exception 'v_token debe ser el SHA-256 (64 hex en minúsculas) del token de la Pico.';
    end if;

    select u.id into v_usuario
    from auth.users as u
    where lower(u.email) = lower(v_correo);
    if v_usuario is null then
        raise exception 'No existe la cuenta % en Authentication > Users. Regístrala primero.', v_correo;
    end if;

    -- 1. El módulo existe, está activo, es del producto de la cuna y usa el token nuevo.
    insert into cuna_private.dispositivos (id, token_sha256, activo, tipo, producto_id)
    values (v_modulo, v_token, true, 'habitacion', v_producto)
    on conflict (id) do update
        set token_sha256 = excluded.token_sha256,
            activo = true,
            tipo = 'habitacion',
            producto_id = excluded.producto_id;

    -- 2. La cuenta pasa a ser dueña activa.
    insert into cuna_private.duenos_dispositivo (dispositivo_id, usuario_id, activo)
    values (v_modulo, v_usuario, true)
    on conflict (dispositivo_id, usuario_id) do update set activo = true;

    -- 3. Bebé vigente: si ya hay uno, se respeta. Si no, se usa el único bebé
    --    de la cuenta (tutor, creador o asignado a otro de sus módulos).
    if cuna_private.bebe_vigente(v_modulo, clock_timestamp()) is null then
        select count(distinct b.id), min(b.id::text)::uuid into v_n, v_bebe
        from cuna_private.bebes as b
        where b.creado_por = v_usuario
           or exists (select 1 from cuna_private.tutores_bebe as t
                      where t.bebe_id = b.id and t.usuario_id = v_usuario)
           or exists (select 1
                      from cuna_private.duenos_dispositivo as d
                      join cuna_private.asignaciones_bebe as a on a.dispositivo_id = d.dispositivo_id
                      where d.usuario_id = v_usuario and d.activo and a.bebe_id = b.id);

        if v_n = 0 then
            raise exception 'La cuenta % no tiene ningún bebé. Créalo desde la web y vuelve a ejecutar.', v_correo;
        elsif v_n > 1 then
            raise exception 'La cuenta % tiene % bebés: asigna el módulo desde la web o fija v_bebe a mano.', v_correo, v_n;
        end if;

        insert into cuna_private.asignaciones_bebe (dispositivo_id, desde, bebe_id)
        values (v_modulo, clock_timestamp(), v_bebe);
    end if;

    -- 4. Telegram: copia los chats ya vinculados en los otros módulos de la cuenta.
    insert into cuna_private.destinatarios_telegram (dispositivo_id, nombre, chat_id, activo)
    select v_modulo, origen.nombre, origen.chat_id, true
    from (
        select distinct on (dest.chat_id) dest.nombre, dest.chat_id
        from cuna_private.destinatarios_telegram as dest
        join cuna_private.duenos_dispositivo as d
          on d.dispositivo_id = dest.dispositivo_id and d.usuario_id = v_usuario and d.activo
        where dest.activo and dest.chat_id is not null and dest.dispositivo_id <> v_modulo
        order by dest.chat_id, dest.creado_en desc
    ) as origen
    where not exists (
        select 1 from cuna_private.destinatarios_telegram as ya
        where ya.dispositivo_id = v_modulo and ya.chat_id = origen.chat_id and ya.activo);

    select count(*) into v_chats
    from cuna_private.destinatarios_telegram
    where dispositivo_id = v_modulo and activo and chat_id is not null;
    if v_chats = 0 then
        raise warning 'Ningún chat de Telegram vinculado: vincúlalo desde la web (Destinatarios de Telegram) para recibir los avisos de la habitación.';
    end if;

    -- 5. La Pico recibe órdenes solo si su cuenta de dispositivo es de este producto.
    if not exists (
        select 1
        from cuna_private.cuentas_dispositivo as c
        join cuna_private.dispositivos as m on m.id = c.device_id
        where c.activo and coalesce(m.producto_id, m.id) = v_producto) then
        raise warning 'No hay cuenta de dispositivo activa del producto %: la Pico no recibirá la orden de activar los sensores.', v_producto;
    end if;

    raise notice 'Listo: % es dueña de % (bebé %, % chat(s) de Telegram).',
        v_correo, v_modulo, cuna_private.bebe_vigente(v_modulo, clock_timestamp()), v_chats;
end;
$$;

-- Comprobación 1: una fila con activo = true, tipo habitacion, producto cuna-01 y un bebe_id.
select disp.id, disp.activo, disp.tipo, disp.producto_id, u.email, d.activo as dueno_activo,
       cuna_private.bebe_vigente(disp.id, now()) as bebe_id
from cuna_private.dispositivos as disp
join cuna_private.duenos_dispositivo as d on d.dispositivo_id = disp.id
join auth.users as u on u.id = d.usuario_id
where disp.id = 'cuna-habitacion-01';

-- Comprobación 2: chats de Telegram que recibirán los avisos de la habitación.
select nombre, chat_id, activo
from cuna_private.destinatarios_telegram
where dispositivo_id = 'cuna-habitacion-01' and activo;

-- Comprobación 3: la cuenta de la Pico (ORDENES_AUTH_EMAIL) debe salir con el
-- mismo producto que la habitación; si no sale ninguna fila, no llegan órdenes.
select u.email as cuenta_pico, c.device_id as modulo_de_la_cuenta,
       coalesce(m.producto_id, m.id) as producto_cuenta, c.activo
from cuna_private.cuentas_dispositivo as c
join auth.users as u on u.id = c.usuario_id
join cuna_private.dispositivos as m on m.id = c.device_id
where coalesce(m.producto_id, m.id) =
      (select coalesce(producto_id, id) from cuna_private.dispositivos where id = 'cuna-habitacion-01');
