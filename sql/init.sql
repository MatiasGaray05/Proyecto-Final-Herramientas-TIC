-- =============================================================================
-- PROYECTO: PLATAFORMA DE TRIAJE DENTAL INTELIGENTE - CLÍNICA DENTAL
-- MOTOR: PostgreSQL 16 (compatible con PostgreSQL 15+)
-- VERSIÓN: 2.0 - ALINEADO AL INFORME DE SINCRONIZACIÓN Y src/schemas.py
-- =============================================================================

BEGIN;

-- =============================================================================
-- 1. TARIFARIO Y SERVICIOS DENTALES (Base de conocimiento estructurada)
-- =============================================================================

CREATE TABLE IF NOT EXISTS servicios_tarifario (
    id SERIAL PRIMARY KEY,
    codigo_servicio VARCHAR(30) UNIQUE,
    categoria VARCHAR(80) NOT NULL,
    nombre_servicio VARCHAR(150) NOT NULL UNIQUE,
    descripcion TEXT NOT NULL,
    precio_ref NUMERIC(10, 2) NOT NULL,
    moneda CHAR(3) NOT NULL DEFAULT 'PEN',
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_servicio_precio
        CHECK (precio_ref >= 0),

    CONSTRAINT chk_servicio_moneda
        CHECK (moneda = 'PEN')
);

CREATE INDEX IF NOT EXISTS idx_servicios_activos
    ON servicios_tarifario(categoria, nombre_servicio)
    WHERE activo = TRUE;

-- =============================================================================
-- 2. CONSULTAS DE PACIENTES Y EVALUACIÓN DE IA (Historial multicanal único)
-- =============================================================================

CREATE TABLE IF NOT EXISTS consultas_pacientes (
    id SERIAL PRIMARY KEY,
    paciente VARCHAR(150) NOT NULL,
    contacto VARCHAR(100),
    canal VARCHAR(20) NOT NULL,
    tipo_consulta VARCHAR(20) NOT NULL DEFAULT 'general',
    mensaje TEXT NOT NULL,

    -- Salida estricta del contrato Pydantic (6 claves obligatorias)
    respuesta_paciente TEXT NOT NULL,
    urgencia VARCHAR(10) NOT NULL,
    servicio_recomendado VARCHAR(150) NOT NULL,
    resumen_odontologo TEXT NOT NULL,
    requiere_alerta BOOLEAN NOT NULL DEFAULT FALSE,
    es_brecha BOOLEAN NOT NULL DEFAULT FALSE,

    -- Trazabilidad opcional (relación al tarifario y metadatos de IA)
    servicio_id INTEGER REFERENCES servicios_tarifario(id) ON DELETE SET NULL,
    proveedor_ia VARCHAR(30) DEFAULT 'openai',
    modelo_ia VARCHAR(100),
    version_prompt VARCHAR(30),

    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_consulta_canal
        CHECK (canal IN ('web', 'telegram')),

    CONSTRAINT chk_consulta_tipo
        CHECK (tipo_consulta IN ('sintoma', 'precio', 'general')),

    CONSTRAINT chk_consulta_urgencia
        CHECK (urgencia IN ('baja', 'media', 'alta')),

    CONSTRAINT chk_consulta_alerta_urgencia_alta
        CHECK (urgencia <> 'alta' OR requiere_alerta = TRUE),

    CONSTRAINT chk_consulta_proveedor_ia
        CHECK (proveedor_ia IS NULL OR proveedor_ia IN ('openai', 'groq'))
);

CREATE INDEX IF NOT EXISTS idx_consultas_urgencia
    ON consultas_pacientes(urgencia);

CREATE INDEX IF NOT EXISTS idx_consultas_canal
    ON consultas_pacientes(canal);

CREATE INDEX IF NOT EXISTS idx_consultas_creado_en
    ON consultas_pacientes(creado_en DESC);

CREATE INDEX IF NOT EXISTS idx_consultas_brechas_activas
    ON consultas_pacientes(creado_en DESC)
    WHERE es_brecha = TRUE;

-- =============================================================================
-- 3. ALERTAS DE URGENCIA (Auditoría de envíos vía n8n / Telegram)
-- =============================================================================

CREATE TABLE IF NOT EXISTS alertas_urgencia (
    id SERIAL PRIMARY KEY,
    consulta_id INTEGER NOT NULL
        REFERENCES consultas_pacientes(id) ON DELETE CASCADE,
    estado_envio VARCHAR(30) NOT NULL DEFAULT 'pendiente',
    canal_alerta VARCHAR(30) NOT NULL DEFAULT 'telegram_n8n',
    destinatario VARCHAR(100),
    intentos INTEGER NOT NULL DEFAULT 1,
    mensaje_error TEXT,
    enviado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_alerta_estado
        CHECK (estado_envio IN ('pendiente', 'enviada', 'fallida')),

    CONSTRAINT chk_alerta_canal
        CHECK (canal_alerta IN ('telegram_n8n')),

    CONSTRAINT chk_alerta_intentos
        CHECK (intentos >= 1)
);

-- Evita alertas duplicadas para una misma consulta
CREATE UNIQUE INDEX IF NOT EXISTS uq_alerta_por_consulta
    ON alertas_urgencia(consulta_id);

CREATE INDEX IF NOT EXISTS idx_alertas_pendientes_o_fallidas
    ON alertas_urgencia(enviado_en DESC)
    WHERE estado_envio IN ('pendiente', 'fallida');

-- =============================================================================
-- 4. BRECHAS DE CONOCIMIENTO (Motor de mejora continua)
-- =============================================================================

CREATE TABLE IF NOT EXISTS brechas_conocimiento (
    id SERIAL PRIMARY KEY,
    consulta_id INTEGER NOT NULL
        REFERENCES consultas_pacientes(id) ON DELETE CASCADE,
    categoria_brecha VARCHAR(50) NOT NULL DEFAULT 'sin_clasificar',
    pregunta_detectada TEXT NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'pendiente',
    nota_resolucion TEXT,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resuelta_en TIMESTAMPTZ,

    CONSTRAINT chk_brecha_estado
        CHECK (estado IN ('pendiente', 'resuelta'))
);

-- Evita registrar la misma consulta dos veces como brecha
CREATE UNIQUE INDEX IF NOT EXISTS uq_brecha_por_consulta
    ON brechas_conocimiento(consulta_id);

CREATE INDEX IF NOT EXISTS idx_brechas_pendientes
    ON brechas_conocimiento(creado_en DESC)
    WHERE estado = 'pendiente';

-- =============================================================================
-- 5. TRIGGERS DE AUDITORÍA TEMPORAL AUTOMÁTICA
-- =============================================================================

CREATE OR REPLACE FUNCTION fn_set_actualizado_en()
RETURNS TRIGGER AS $$
BEGIN
    NEW.actualizado_en = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_servicios_actualizado_en ON servicios_tarifario;
CREATE TRIGGER trg_servicios_actualizado_en
BEFORE UPDATE ON servicios_tarifario
FOR EACH ROW
EXECUTE FUNCTION fn_set_actualizado_en();

CREATE OR REPLACE FUNCTION fn_sync_brecha_estado()
RETURNS TRIGGER AS $$
BEGIN
    NEW.actualizado_en = NOW();

    IF NEW.estado = 'resuelta' AND OLD.estado IS DISTINCT FROM 'resuelta' THEN
        NEW.resuelta_en = NOW();
    ELSIF NEW.estado = 'pendiente' THEN
        NEW.resuelta_en = NULL;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_brechas_sync_estado ON brechas_conocimiento;
CREATE TRIGGER trg_brechas_sync_estado
BEFORE UPDATE ON brechas_conocimiento
FOR EACH ROW
EXECUTE FUNCTION fn_sync_brecha_estado();

COMMIT;
