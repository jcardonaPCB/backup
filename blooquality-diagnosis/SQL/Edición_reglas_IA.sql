UPDATE tenant_data.inventario_total
SET nombre_producto = 'Jabon Antibacterial'
WHERE EXTRACT(YEAR FROM fecha) = 2023
AND codigo_unico = 'ASEO-001';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Antibacterial Liquido'
WHERE EXTRACT(YEAR FROM fecha) = 2026
AND EXTRACT(MONTH FROM fecha) = 1
AND codigo_unico = 'ASEO-001';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Papel H industrual'
WHERE EXTRACT(YEAR FROM fecha) = 2024
AND codigo_unico = 'ASEO-002';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'P.H. industrial x6'
WHERE EXTRACT(YEAR FROM fecha) = 2025
AND EXTRACT(MONTH FROM fecha) = 7
AND codigo_unico = 'ASEO-002';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Desinfectante M 4L'
WHERE EXTRACT(YEAR FROM fecha) = 2023
AND codigo_unico = 'ASEO-003';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Des MultiUsos'
WHERE EXTRACT(YEAR FROM fecha) = 2024
AND EXTRACT(MONTH FROM fecha) = 10
AND codigo_unico = 'ASEO-003';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Bolsa N Basura 50'
WHERE EXTRACT(YEAR FROM fecha) = 2023
AND codigo_unico = 'ASEO-004';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Bolsa N Basura 50'
WHERE EXTRACT(YEAR FROM fecha) = 2025
AND EXTRACT(MONTH FROM fecha) = 2
AND codigo_unico = 'ASEO-004';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'ES'
WHERE EXTRACT(YEAR FROM fecha) = 2023
AND codigo_unico = 'ASEO-005';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Bolsa N Basura 50'
WHERE EXTRACT(YEAR FROM fecha) = 2025
AND EXTRACT(MONTH FROM fecha) = 2
AND codigo_unico = 'ASEO-005';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Bolsa N Basura 50'
WHERE EXTRACT(YEAR FROM fecha) = 2023
AND codigo_unico = 'ASEO-006';

UPDATE tenant_data.inventario_total
SET nombre_producto = 'Bolsa N Basura 50'
WHERE EXTRACT(YEAR FROM fecha) = 2025
AND EXTRACT(MONTH FROM fecha) = 2
AND codigo_unico = 'ASEO-006';

-- Pruebas Regla IA
SELECT
	failed_value,
	COUNT (*) AS conteo
FROM bq_results.failed_records_audit
WHERE rule_id = '1'
GROUP BY failed_value
ORDER BY failed_value


-- 2

SELECT 
	I.codigo_unico,
    I.categoria,
    I.nombre_producto,
    T.failed_value,
    COUNT(failed_value) AS cantidad_hallazgos
FROM bq_results.failed_records_audit AS T
LEFT JOIN tenant_data.inventario_total AS I 
    ON I.id::text = T.record_id
WHERE T.rule_id = '2' AND T.failed_value NOT IN('DESCONOCIDO','OTRO','???','N/A')
GROUP BY 
    I.categoria,
    I.nombre_producto,
	I.codigo_unico,
    T.failed_value
ORDER BY 
    I.codigo_unico;

SELECT 
	I.codigo_unico,
    I.categoria,
    I.nombre_producto,
    T.failed_value
FROM bq_results.failed_records_audit AS T
LEFT JOIN tenant_data.inventario_total AS I 
    ON I.id::text = T.record_id
WHERE T.rule_id = '33' 
GROUP BY 
    I.categoria,
    I.nombre_producto,
	I.codigo_unico,
    T.failed_value
ORDER BY 
    I.categoria DESC;

