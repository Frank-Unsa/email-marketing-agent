-- ===================================================================
-- MIGRACIÓN: Soporte para flujo individual de suscriptores
-- Fecha: 2025-10-01
-- Descripción: Mejoras para rastrear el progreso individual de cada
--              suscriptor en las estrategias de automatización
-- ===================================================================

-- 1. Agregar columna motivo_avance para rastrear por qué avanzó
ALTER TABLE interacciones_boletines 
ADD COLUMN IF NOT EXISTS motivo_avance VARCHAR(50) NULL 
COMMENT 'Motivo del avance: apertura, click, expiracion, tiempo, inicio_estrategia'
AFTER proximo_envio_programado_at;

-- 2. Agregar índice para optimizar consultas frecuentes
ALTER TABLE interacciones_boletines 
ADD INDEX IF NOT EXISTS idx_sub_estrategia_estado (subscriber_estrategia_id, estado_interaccion_id);

-- 3. Agregar estado 'completado' para interacciones
INSERT IGNORE INTO estados_interacciones (nombre, descripcion) 
VALUES ('completado', 'Boletín completó su ciclo y se avanzó al siguiente');

-- 4. Crear vista para monitorear el progreso individual
CREATE OR REPLACE VIEW v_progreso_individual AS
SELECT 
    se.id as subscriber_estrategia_id,
    s.email,
    s.nombre as subscriber_nombre,
    e.nombre as estrategia_nombre,
    se.paso_actual,
    b_actual.titulo as boletin_actual,
    b_actual.orden as orden_actual,
    b_actual.condicion_avance,
    ib.estado_interaccion_id,
    ei.nombre as estado_interaccion,
    ib.enviado_at,
    ib.abierto_at,
    ib.primer_clic_at,
    ib.expira_at,
    ib.proximo_envio_programado_at,
    ib.motivo_avance,
    es.nombre as estado_estrategia,
    se.fecha_inicio,
    se.fecha_completado,
    -- Tiempo restante hasta expiración (en horas)
    TIMESTAMPDIFF(HOUR, NOW(), ib.expira_at) as horas_hasta_expiracion,
    -- Tiempo restante hasta próximo envío (en minutos)
    TIMESTAMPDIFF(MINUTE, NOW(), ib.proximo_envio_programado_at) as minutos_hasta_proximo_envio,
    -- Total de boletines en la estrategia
    (SELECT COUNT(*) FROM boletines WHERE estrategia_id = e.id AND activo = TRUE) as total_boletines,
    -- Progreso porcentual
    ROUND((se.paso_actual / (SELECT COUNT(*) FROM boletines WHERE estrategia_id = e.id AND activo = TRUE)) * 100, 2) as progreso_porcentaje
FROM subscriber_estrategias se
JOIN subscribers s ON se.subscriber_id = s.id
JOIN estrategias e ON se.estrategia_id = e.id
JOIN estados_estrategias es ON se.estado_estrategia_id = es.id
LEFT JOIN boletines b_actual ON se.ultimo_boletin_enviado_id = b_actual.id
LEFT JOIN interacciones_boletines ib ON (
    ib.subscriber_estrategia_id = se.id 
    AND ib.id = (
        SELECT MAX(id) FROM interacciones_boletines 
        WHERE subscriber_estrategia_id = se.id
    )
)
LEFT JOIN estados_interacciones ei ON ib.estado_interaccion_id = ei.id
WHERE es.nombre IN ('nuevo', 'activo', 'pausado')
ORDER BY se.id DESC;

-- 5. Crear vista para identificar suscriptores bloqueados
CREATE OR REPLACE VIEW v_suscriptores_bloqueados AS
SELECT 
    se.id as subscriber_estrategia_id,
    s.email,
    e.nombre as estrategia_nombre,
    b.titulo as boletin_bloqueado,
    b.condicion_avance as condicion_requerida,
    ib.enviado_at,
    ib.expira_at,
    TIMESTAMPDIFF(HOUR, ib.enviado_at, NOW()) as horas_desde_envio,
    TIMESTAMPDIFF(HOUR, NOW(), ib.expira_at) as horas_hasta_expiracion,
    ei.nombre as estado_actual,
    CASE 
        WHEN b.condicion_avance = 'apertura' AND ib.abierto_at IS NULL THEN 'Esperando apertura'
        WHEN b.condicion_avance = 'click' AND ib.primer_clic_at IS NULL THEN 'Esperando click'
        WHEN b.condicion_avance = 'tiempo' AND NOW() < ib.proximo_envio_programado_at THEN 'Esperando tiempo'
        WHEN b.condicion_avance = 'tiempo_o_apertura' AND ib.abierto_at IS NULL AND NOW() < ib.expira_at THEN 'Esperando apertura o tiempo'
        ELSE 'Estado desconocido'
    END as razon_bloqueo
FROM subscriber_estrategias se
JOIN subscribers s ON se.subscriber_id = s.id
JOIN estrategias e ON se.estrategia_id = e.id
JOIN interacciones_boletines ib ON (
    ib.subscriber_estrategia_id = se.id 
    AND ib.id = (
        SELECT MAX(id) FROM interacciones_boletines 
        WHERE subscriber_estrategia_id = se.id
    )
)
JOIN boletines b ON ib.boletin_id = b.id
JOIN estados_interacciones ei ON ib.estado_interaccion_id = ei.id
JOIN estados_estrategias es ON se.estado_estrategia_id = es.id
WHERE es.nombre = 'activo'
  AND ei.nombre NOT IN ('completado', 'expirado')
  AND (
      (b.condicion_avance = 'apertura' AND ib.abierto_at IS NULL)
      OR (b.condicion_avance = 'click' AND ib.primer_clic_at IS NULL)
      OR (b.condicion_avance = 'tiempo' AND NOW() < ib.proximo_envio_programado_at)
      OR (b.condicion_avance = 'tiempo_o_apertura' AND ib.abierto_at IS NULL AND NOW() < ib.expira_at)
  )
ORDER BY horas_desde_envio DESC;

-- 6. Limpiar datos de prueba incorrectos (opcional - comentar si no deseas ejecutar)
-- UPDATE interacciones_boletines 
-- SET estado_interaccion_id = (SELECT id FROM estados_interacciones WHERE nombre = 'expirado')
-- WHERE estado_interaccion_id IN (SELECT id FROM estados_interacciones WHERE nombre IN ('programado', 'enviado'))
--   AND expira_at < NOW();

-- ===================================================================
-- FIN DE MIGRACIÓN
-- ===================================================================

-- Verificar cambios
SHOW COLUMNS FROM interacciones_boletines LIKE 'motivo_avance';
SELECT * FROM estados_interacciones WHERE nombre = 'completado';
SHOW INDEX FROM interacciones_boletines WHERE Key_name = 'idx_sub_estrategia_estado';
