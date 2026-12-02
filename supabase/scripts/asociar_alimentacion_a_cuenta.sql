-- =============================================================================
-- Asociar el módulo de alimentación a una cuenta (para poder crear tomas)
-- Ejecutar a mano en el SQL Editor de Supabase (rol postgres / service_role).
-- No forma parte de las migraciones y no se ejecuta solo.
-- =============================================================================
-- Por qué la web dice "no tienes permisos": crear_toma exige que la cuenta sea
-- dueña ACTIVA del módulo (cuna_private.duenos_dispositivo) y que el módulo
-- tenga un bebé vigente (cuna_private.asignaciones_bebe).
--
-- Es idempotente: se puede ejecutar más de una vez.
--
-- AJUSTA SOLO ESTO:
--   v_correo   cuenta que será dueña (debe existir ya en Authentication > Users)
--   v_modulo   id del módulo (el mismo ALIMENTACION_DEVICE_ID del firmware)
--   v_producto producto de la cuna. DEBE ser el mismo ORDENES_PRODUCTO_ID del
--              secrets.py de la Pico (el de sus otros módulos, p. ej. 'cuna-01').
--   v_token    SOLO si el módulo aún no existe en cuna_private.dispositivos:
--              SHA-256 (64 hex) del token de la Pico. Si ya existe, no se toca.
--
-- Por qué la Pico no recibía la orden de pesar: tomar_orden_modulo() solo entrega
-- a la cuenta de la Pico las órdenes de módulos de SU producto
-- (coalesce(producto_id, id)). Un módulo sin producto_id queda como producto
-- 'cuna-alimentacion-01' y la web crea la orden, pero la Pico nunca la ve.
-- La cuenta Auth de la Pico (ORDENES_AUTH_EMAIL) debe estar en
-- cuna_private.cuentas_dispositivo, vinculada a un módulo de ese mismo producto;
-- no puede ser la cuenta dueña de v_correo.
-- =============================================================================

do $$
declare
    v_correo constant text := 'aura@gmail.com';
    v_modulo constant text := 'cuna-alimentacion-01';
    v_producto constant text := 'cuna-01';
    v_token  constant text := '7306a714a4a0b333f1b8d1360fe9524cd6d4f77a0c2c5c6ac9e9e4e22b48e19c';

    v_usuario uuid;
    v_bebe uuid;
    v_n int;
begin
    select u.id into v_usuario
    from auth.users as u
    where lower(u.email) = lower(v_correo);
    if v_usuario is null then
        raise exception 'No existe la cuenta % en Authentication > Users. Regístrala primero.', v_correo;
    end if;

    -- 1. El módulo debe existir y estar activo.
    if not exists (select 1 from cuna_private.dispositivos where id = v_modulo) then
        if v_token !~ '^[0-9a-f]{64}$' then
            raise exception 'El módulo % no existe: pon en v_token el SHA-256 del token de la Pico.', v_modulo;
        end if;
        insert into cuna_private.dispositivos (id, token_sha256, activo, tipo, producto_id)
        values (v_modulo, v_token, true, 'alimentacion', v_producto);
    else
        update cuna_private.dispositivos
        set activo = true, tipo = 'alimentacion', producto_id = v_producto
        where id = v_modulo;
    end if;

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

    raise notice 'Listo: % es dueña de % con bebé %.',
        v_correo, v_modulo, cuna_private.bebe_vigente(v_modulo, clock_timestamp());
end;
$$;

-- Comprobación: debe devolver una fila con activo = true y un bebe_id.
select d.dispositivo_id, u.email, d.activo,
       cuna_private.bebe_vigente(d.dispositivo_id, now()) as bebe_id
from cuna_private.duenos_dispositivo as d
join auth.users as u on u.id = d.usuario_id
where d.dispositivo_id = 'cuna-alimentacion-01';

-- Comprobación de la entrega de órdenes: la cuenta de la Pico (su correo es el
-- ORDENES_AUTH_EMAIL) debe aparecer con el MISMO producto que el módulo de
-- alimentación. Si producto_cuenta y producto_alimentacion difieren, o no sale
-- ninguna fila, la Pico no recibirá la orden de pesar.
select u.email as cuenta_pico,
       c.device_id as modulo_de_la_cuenta,
       coalesce(m.producto_id, m.id) as producto_cuenta,
       coalesce(a.producto_id, a.id) as producto_alimentacion,
       c.activo
from cuna_private.cuentas_dispositivo as c
join auth.users as u on u.id = c.usuario_id
join cuna_private.dispositivos as m on m.id = c.device_id
cross join cuna_private.dispositivos as a
where a.id = 'cuna-alimentacion-01';
