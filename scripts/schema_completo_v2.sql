-- ===================================================================
-- SCHEMA COMPLETO - Sistema de Automatización de Email Marketing v2.0
-- Fecha: 2025-10-01
-- Descripción: Base de datos optimizada con flujo individual por suscriptor
-- ===================================================================

-- Eliminar base de datos existente (CUIDADO: Esto borra todo)
DROP DATABASE IF EXISTS marketing_db;

-- Crear base de datos
CREATE DATABASE marketing_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE marketing_db;

-- ===================================================================
-- 1. TABLAS DE CATÁLOGOS
-- ===================================================================

-- Estados de estrategias
CREATE TABLE estados_estrategias (
    id INT PRIMARY KEY AUTO_INCREMENT,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    descripcion TEXT,
    INDEX idx_nombre (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO estados_estrategias (nombre, descripcion) VALUES
('nuevo', 'Suscriptor recién agregado a la estrategia'),
('activo', 'Estrategia en progreso, enviando boletines'),
('pausado', 'Estrategia temporalmente pausada'),
('completado', 'Todos los boletines fueron enviados'),
('abandonado', 'Suscriptor dejó de interactuar'),
('cancelado', 'Estrategia cancelada manualmente');

-- Estados de interacciones con boletines
CREATE TABLE estados_interacciones (
    id INT PRIMARY KEY AUTO_INCREMENT,
    nombre VARCHAR(100) NOT NULL UNIQUE,
    descripcion TEXT,
    INDEX idx_nombre (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO estados_interacciones (nombre, descripcion) VALUES
('programado', 'Boletín programado para envío'),
('enviado', 'Boletín enviado pero no entregado aún'),
('entregado', 'Boletín entregado al servidor del destinatario'),
('abierto', 'Boletín abierto por el suscriptor'),
('clic', 'Suscriptor hizo clic en algún enlace'),
('rebote', 'Email rebotado'),
('spam', 'Marcado como spam'),
('expirado', 'Boletín expiró sin cumplir condición'),
('completado', 'Boletín completó su ciclo y se avanzó al siguiente');

-- ===================================================================
-- 2. TABLAS PRINCIPALES
-- ===================================================================

-- Productos
CREATE TABLE productos (
    id INT PRIMARY KEY AUTO_INCREMENT,
    nombre VARCHAR(255) NOT NULL,
    descripcion TEXT,
    activo BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_activo (activo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Estrategias de automatización
CREATE TABLE estrategias (
    id INT PRIMARY KEY AUTO_INCREMENT,
    producto_id INT NOT NULL,
    nombre VARCHAR(255) NOT NULL,
    descripcion TEXT,
    activa BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (producto_id) REFERENCES productos(id) ON DELETE CASCADE,
    INDEX idx_producto (producto_id),
    INDEX idx_activa (activa)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Boletines dentro de estrategias
CREATE TABLE boletines (
    id INT PRIMARY KEY AUTO_INCREMENT,
    estrategia_id INT NOT NULL,
    mailrelay_campaign_id INT NOT NULL,
    tipo VARCHAR(50) NOT NULL COMMENT 'informativo, testimonio, venta_suave, venta_fuerte',
    orden INT NOT NULL COMMENT 'Orden de envío en la secuencia',
    titulo VARCHAR(255),
    
    -- Configuración de tiempos
    tiempo_vida_horas INT DEFAULT 72 COMMENT 'Horas antes de que expire el boletín',
    delay_si_abre_horas INT DEFAULT 24 COMMENT 'Horas de espera si abre el email',
    delay_si_click_horas INT DEFAULT 2 COMMENT 'Horas de espera si hace click',
    delay_default_horas INT DEFAULT 24 COMMENT 'Horas de espera por defecto',
    
    -- Condición para avanzar al siguiente
    condicion_avance ENUM('tiempo', 'apertura', 'click', 'tiempo_o_apertura') DEFAULT 'tiempo',
    
    activo BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (estrategia_id) REFERENCES estrategias(id) ON DELETE CASCADE,
    FOREIGN KEY (mailrelay_campaign_id) REFERENCES campaigns_mailrelay(id),
    INDEX idx_estrategia (estrategia_id),
    INDEX idx_orden (estrategia_id, orden),
    INDEX idx_mailrelay (mailrelay_campaign_id),
    UNIQUE KEY unique_estrategia_orden (estrategia_id, orden)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Suscriptores
CREATE TABLE subscribers (
    id INT PRIMARY KEY AUTO_INCREMENT,
    mailrelay_subscriber_id INT NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL UNIQUE,
    nombre VARCHAR(255),
    whatsapp_phone VARCHAR(20),
    estado_mailrelay VARCHAR(50) DEFAULT 'activo' COMMENT 'activo, inactivo, no_confirmado, desuscrito',
    fecha_suscripcion TIMESTAMP,
    fecha_ultima_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_email (email),
    INDEX idx_mailrelay (mailrelay_subscriber_id),
    INDEX idx_estado (estado_mailrelay),
    INDEX idx_whatsapp (whatsapp_phone)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Grupos de Mailrelay
CREATE TABLE grupos_mailrelay (
    id INT PRIMARY KEY AUTO_INCREMENT,
    mailrelay_group_id INT NOT NULL UNIQUE,
    nombre VARCHAR(255) NOT NULL,
    descripcion TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_mailrelay (mailrelay_group_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Relación Suscriptores-Grupos
CREATE TABLE subscriber_grupos (
    id INT PRIMARY KEY AUTO_INCREMENT,
    subscriber_id INT NOT NULL,
    grupo_id INT NOT NULL,
    fecha_asignacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subscriber_id) REFERENCES subscribers(id) ON DELETE CASCADE,
    FOREIGN KEY (grupo_id) REFERENCES grupos_mailrelay(id) ON DELETE CASCADE,
    UNIQUE KEY unique_subscriber_grupo (subscriber_id, grupo_id),
    INDEX idx_subscriber (subscriber_id),
    INDEX idx_grupo (grupo_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Relación Grupos-Estrategias
CREATE TABLE grupo_estrategias (
    id INT PRIMARY KEY AUTO_INCREMENT,
    grupo_id INT NOT NULL,
    estrategia_id INT NOT NULL,
    activo BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (grupo_id) REFERENCES grupos_mailrelay(id) ON DELETE CASCADE,
    FOREIGN KEY (estrategia_id) REFERENCES estrategias(id) ON DELETE CASCADE,
    UNIQUE KEY unique_grupo_estrategia (grupo_id, estrategia_id),
    INDEX idx_grupo (grupo_id),
    INDEX idx_estrategia (estrategia_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- 3. TABLA CLAVE: PROGRESO DE SUSCRIPTOR EN ESTRATEGIA
-- ===================================================================

CREATE TABLE subscriber_estrategias (
    id INT PRIMARY KEY AUTO_INCREMENT,
    subscriber_id INT NOT NULL,
    estrategia_id INT NOT NULL,
    estado_estrategia_id INT NOT NULL,
    
    -- Progreso actual
    paso_actual INT DEFAULT 0 COMMENT 'Número de orden del último boletín enviado',
    ultimo_boletin_enviado_id INT,
    
    -- Fechas importantes
    fecha_inicio TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fecha_ultimo_envio TIMESTAMP NULL,
    fecha_completado TIMESTAMP NULL,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    FOREIGN KEY (subscriber_id) REFERENCES subscribers(id) ON DELETE CASCADE,
    FOREIGN KEY (estrategia_id) REFERENCES estrategias(id) ON DELETE CASCADE,
    FOREIGN KEY (estado_estrategia_id) REFERENCES estados_estrategias(id),
    FOREIGN KEY (ultimo_boletin_enviado_id) REFERENCES boletines(id) ON DELETE SET NULL,
    
    UNIQUE KEY unique_subscriber_estrategia (subscriber_id, estrategia_id),
    INDEX idx_subscriber (subscriber_id),
    INDEX idx_estrategia (estrategia_id),
    INDEX idx_estado (estado_estrategia_id),
    INDEX idx_paso (paso_actual)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- 4. TABLA CLAVE: INTERACCIONES INDIVIDUALES CON BOLETINES
-- ===================================================================

CREATE TABLE interacciones_boletines (
    id INT PRIMARY KEY AUTO_INCREMENT,
    subscriber_estrategia_id INT NOT NULL,
    boletin_id INT NOT NULL,
    
    -- Referencia a Mailrelay
    mailrelay_sent_campaign_id INT,
    mailrelay_sent_email_id INT,
    
    -- Estado actual
    estado_interaccion_id INT NOT NULL,
    
    -- Fechas de eventos
    enviado_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    entregado_at TIMESTAMP NULL,
    abierto_at TIMESTAMP NULL,
    primer_clic_at TIMESTAMP NULL,
    ultimo_evento_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    -- Gestión de tiempos (CRÍTICO para flujo individual)
    expira_at TIMESTAMP NULL COMMENT 'Fecha límite para que cumpla la condición',
    proximo_envio_programado_at TIMESTAMP NULL COMMENT 'Cuándo enviar el siguiente boletín',
    motivo_avance VARCHAR(50) NULL COMMENT 'inicio_estrategia, cumplió_apertura, cumplió_click, cumplió_tiempo, expiró_sin_abrir, expiró_sin_click, expiró',
    
    -- Métricas
    total_clicks INT DEFAULT 0,
    total_aperturas INT DEFAULT 0,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    FOREIGN KEY (subscriber_estrategia_id) REFERENCES subscriber_estrategias(id) ON DELETE CASCADE,
    FOREIGN KEY (boletin_id) REFERENCES boletines(id) ON DELETE CASCADE,
    FOREIGN KEY (estado_interaccion_id) REFERENCES estados_interacciones(id),
    
    INDEX idx_subscriber_estrategia (subscriber_estrategia_id),
    INDEX idx_boletin (boletin_id),
    INDEX idx_estado (estado_interaccion_id),
    INDEX idx_proximo_envio (proximo_envio_programado_at),
    INDEX idx_sub_estrategia_estado (subscriber_estrategia_id, estado_interaccion_id) COMMENT 'Optimización para consultas frecuentes'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- 5. TABLAS DE MÉTRICAS DETALLADAS
-- ===================================================================

-- Clics en boletines
CREATE TABLE clicks (
    id INT PRIMARY KEY AUTO_INCREMENT,
    interaccion_id INT NOT NULL,
    url TEXT,
    browser VARCHAR(100),
    os VARCHAR(100),
    device VARCHAR(50),
    ip VARCHAR(45),
    city VARCHAR(100),
    region VARCHAR(100),
    country VARCHAR(100),
    clicked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (interaccion_id) REFERENCES interacciones_boletines(id) ON DELETE CASCADE,
    INDEX idx_interaccion (interaccion_id),
    INDEX idx_clicked_at (clicked_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Impresiones (aperturas) de boletines
CREATE TABLE impresiones (
    id INT PRIMARY KEY AUTO_INCREMENT,
    interaccion_id INT NOT NULL,
    browser VARCHAR(100),
    os VARCHAR(100),
    device VARCHAR(50),
    ip VARCHAR(45),
    city VARCHAR(100),
    region VARCHAR(100),
    country VARCHAR(100),
    opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (interaccion_id) REFERENCES interacciones_boletines(id) ON DELETE CASCADE,
    INDEX idx_interaccion (interaccion_id),
    INDEX idx_opened_at (opened_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- 6. TABLA DE LOGS DEL AGENTE
-- ===================================================================

CREATE TABLE agente_logs (
    id INT PRIMARY KEY AUTO_INCREMENT,
    accion VARCHAR(100) NOT NULL COMMENT 'sync_subscribers, send_campaign, etc',
    nivel VARCHAR(20) DEFAULT 'info' COMMENT 'info, warning, error',
    tipo VARCHAR(50) COMMENT 'sync, send, update, etc',
    estrategia_id INT,
    subscriber_id INT,
    detalles TEXT,
    exitoso BOOLEAN DEFAULT TRUE,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (estrategia_id) REFERENCES estrategias(id) ON DELETE SET NULL,
    FOREIGN KEY (subscriber_id) REFERENCES subscribers(id) ON DELETE SET NULL,
    INDEX idx_accion (accion),
    INDEX idx_nivel (nivel),
    INDEX idx_created_at (created_at),
    INDEX idx_estrategia (estrategia_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ===================================================================
-- 7. TABLA TEMPORAL: CAMPAIGNS MAILRELAY (hasta integración completa)
-- ===================================================================

CREATE TABLE campaigns_mailrelay (
    id INT PRIMARY KEY,
    nombre VARCHAR(255),
    subject VARCHAR(500),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Insertar algunas campañas de ejemplo
INSERT INTO campaigns_mailrelay (id, nombre, subject) VALUES
(3, 'Campaña Bienvenida', 'Bienvenido a nuestra comunidad'),
(4, 'Campaña Valor', 'Conoce los beneficios'),
(5, 'Campaña Testimonios', 'Lo que dicen nuestros clientes'),
(6, 'Campaña Oferta', 'Oferta especial para ti');

-- ===================================================================
-- 8. VISTAS ÚTILES
-- ===================================================================

-- Vista: Progreso individual de cada suscriptor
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

-- Vista: Suscriptores bloqueados esperando condiciones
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

-- Vista: Suscriptores activos
CREATE OR REPLACE VIEW v_subscribers_activos AS
SELECT 
    s.*,
    GROUP_CONCAT(gm.nombre) as grupos
FROM subscribers s
LEFT JOIN subscriber_grupos sg ON s.id = sg.subscriber_id
LEFT JOIN grupos_mailrelay gm ON sg.grupo_id = gm.id
WHERE s.estado_mailrelay = 'activo'
GROUP BY s.id;

-- ===================================================================
-- FIN DEL SCHEMA
-- ===================================================================

-- Mostrar resumen
SELECT 'Schema creado exitosamente!' as mensaje;
SELECT COUNT(*) as total_tablas FROM information_schema.tables WHERE table_schema = 'marketing_db';
SELECT COUNT(*) as total_vistas FROM information_schema.views WHERE table_schema = 'marketing_db';
