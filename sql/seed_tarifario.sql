-- =============================================================================
-- CARGA INICIAL DE TARIFARIO BASE Y DATOS DE REFERENCIA - CLÍNICA DENTAL
-- Moneda referencial: Soles peruanos (PEN)
-- =============================================================================

BEGIN;

INSERT INTO servicios_tarifario (codigo_servicio, categoria, nombre_servicio, descripcion, precio_ref, moneda, activo)
VALUES
    ('PREV-01', 'Prevención', 'Consulta y Evaluación Odontológica', 'Diagnóstico clínico integral, odontograma y plan de tratamiento. Horario: Lun-Vie 8:00 a 20:00, Sáb 9:00 a 13:00.', 50.00, 'PEN', TRUE),
    ('PREV-02', 'Prevención', 'Profilaxis y Destartraje Ultrasónico', 'Limpieza dental profunda con ultrasonido, remoción de sarro y pulido dental.', 120.00, 'PEN', TRUE),
    ('REST-01', 'Restauración', 'Curación Dental Simple con Resina', 'Restauración estética de caries superficial o moderada con resina fotocurada.', 130.00, 'PEN', TRUE),
    ('ENDO-01', 'Endodoncia', 'Tratamiento de Conducto (Endodoncia)', 'Atención de dolor intenso, pulpitis o infección radicular en piezas dentales.', 450.00, 'PEN', TRUE),
    ('CIR-01', 'Cirugía', 'Extracción Dental Simple', 'Exodoncia de pieza dental sin retención ósea bajo anestesia local.', 150.00, 'PEN', TRUE),
    ('EST-01', 'Estética', 'Blanqueamiento Dental LED', 'Aclaramiento dental profesional en consultorio con protección gingival.', 380.00, 'PEN', TRUE),
    ('ORT-01', 'Ortodoncia', 'Evaluación e Instalación de Brackets Metálicos', 'Diagnóstico ortodóntico y colocación inicial de aparatología fija.', 950.00, 'PEN', TRUE),
    ('URG-01', 'Urgencias', 'Atención de Urgencia Odontológica', 'Manejo inmediato de dolor agudo, inflamación facial, absceso, sangrado persistente o fractura dental.', 100.00, 'PEN', TRUE)
ON CONFLICT (nombre_servicio) DO NOTHING;

COMMIT;
