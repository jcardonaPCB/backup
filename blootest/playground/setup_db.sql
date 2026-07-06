-- Tabla de prueba para el playground de reglas
DROP TABLE IF EXISTS datos_personales;

CREATE TABLE datos_personales (
    id              SERIAL PRIMARY KEY,
    nombre          VARCHAR(150),
    telefono        VARCHAR(30),
    numero_id       VARCHAR(20),
    correo          VARCHAR(150)
);

-- Datos de prueba: mezcla de registros válidos e inválidos
INSERT INTO datos_personales (nombre, telefono, numero_id, correo) VALUES
-- Válidos
('JUAN CARLOS CARDONA',    '3001234567',   '1020304050',   'juan.cardona@empresa.com'),
('MARIA ELENA TORRES',     '3159876543',   '52345678',     'maria.torres@corp.co'),
('PEDRO ANTONIO GOMEZ',    '3187654321',   '80123456',     'pedro.gomez@biz.com'),
('ANA LUCIA RODRIGUEZ',    '6012345678',   '43210987',     'ana.rodriguez@empresa.com'),
('CARLOS MARIO PEREZ',     '3204567890',   '71234567',     'carlos.perez@corp.co'),
-- Nulos y vacíos
('LAURA SOFIA JIMENEZ',    NULL,           '39876543',     'laura.jimenez@empresa.com'),
(NULL,                     '3001111111',   '12345678',     'sin.nombre@empresa.com'),
('ANDRES FELIPE CASTRO',   '3002222222',   NULL,           'andres.castro@empresa.com'),
('DIANA MARCELA VARGAS',   '3003333333',   '65432109',     NULL),
('',                       '3004444444',   '87654321',     'vacio@empresa.com'),
-- Formatos inválidos
('juan perez',             '123',          '1020304050',   'no-es-correo'),
('SERGIO RUIZ',            'abc-def-ghij', 'AB12345',      'sergio@@ruiz.com'),
('claudia montoya',        '300 123 4567', '99999999',     'claudia@'),
('ROBERTO SILVA',          '3005555555',   '1020304050',   'roberto@gmail.com'),
-- Duplicados (mismo numero_id)
('CAMILA HERRERA',         '3006666666',   '11111111',     'camila.herrera@empresa.com'),
('VALENTINA HERRERA',      '3007777777',   '11111111',     'valentina.h@empresa.com'),
-- Correos personales
('FELIPE MORA',            '3008888888',   '22222222',     'felipe.mora@hotmail.com'),
('ISABELLA PINTO',         '3009999999',   '33333333',     'isabella@yahoo.com'),
-- Teléfonos con formato mixto
('DAVID ESPINOSA',         '+573201234567','44444444',     'david.espinosa@empresa.com'),
('SARA MENDEZ',            '57-300-9876543','55555555',    'sara.mendez@empresa.com');

-- Correos reales con problemas de calidad de datos
INSERT INTO datos_personales (nombre, telefono, numero_id, correo) VALUES
-- Dominio incompleto (.c en lugar de .com)
('PROVEEDOR 01',  '3010000001', '60000001', 'notificaciones.intermodal@navesof.c'),
('PROVEEDOR 02',  '3010000002', '60000002', 'notificaciones.intermodal@navesof.c'),
('PROVEEDOR 03',  '3010000003', '60000003', 'notificaciones.intermodal@navesof.c'),
('PROVEEDOR 04',  '3010000004', '60000004', 'intineraries@email.spiritairlines.c'),
('PROVEEDOR 05',  '3010000005', '60000005', 'notificaciones.intermodal@navesof.c'),
('PROVEEDOR 06',  '3010000006', '60000006', 'notificaciones.intermodal@navesof.c'),
('PROVEEDOR 07',  '3010000007', '60000007', 'intineraries@email.spiritairlines.c'),
('PROVEEDOR 08',  '3010000008', '60000008', 'notificaciones.intermodal@navesof.c'),
('PROVEEDOR 09',  '3010000009', '60000009', 'notificaciones.intermodal@navesof.c'),
('PROVEEDOR 10',  '3010000010', '60000010', 'notificaciones.intermodal@navesof.c'),
-- Mayúsculas + guion bajo antes de @ (HOTMAIL)
('PROVEEDOR 11',  '3010000011', '60000011', 'SERVIMECANICA2022_@HOTMAIL.COM'),
('PROVEEDOR 12',  '3010000012', '60000012', 'SERVIMECANICA2022_@HOTMAIL.COM'),
('PROVEEDOR 13',  '3010000013', '60000013', 'SERVIMECANICA2022_@HOTMAIL.COM'),
('PROVEEDOR 14',  '3010000014', '60000014', 'SERVIMECANICA2022_@HOTMAIL.COM'),
('PROVEEDOR 15',  '3010000015', '60000015', 'SERVIMECANICA2022_@HOTMAIL.COM'),
-- Múltiples correos en un mismo campo (con espacio)
('PROVEEDOR 16',  '3010000016', '60000016', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
('PROVEEDOR 17',  '3010000017', '60000017', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
('PROVEEDOR 18',  '3010000018', '60000018', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
('PROVEEDOR 19',  '3010000019', '60000019', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
('PROVEEDOR 20',  '3010000020', '60000020', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
('PROVEEDOR 21',  '3010000021', '60000021', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
('PROVEEDOR 22',  '3010000022', '60000022', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
('PROVEEDOR 23',  '3010000023', '60000023', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
('PROVEEDOR 24',  '3010000024', '60000024', 'chrislyn.ayeras@grace.com, lina.florez@grace.com'),
-- Múltiples correos sin espacio (separados solo por coma)
('PROVEEDOR 25',  '3010000025', '60000025', 'mcalle@atlas.com.co,jefeadministrativomed@atlas.com.co'),
('PROVEEDOR 26',  '3010000026', '60000026', 'mcalle@atlas.com.co,jefeadministrativomed@atlas.com.co'),
('PROVEEDOR 27',  '3010000027', '60000027', 'mcalle@atlas.com.co,jefeadministrativomed@atlas.com.co'),
('PROVEEDOR 28',  '3010000028', '60000028', 'mcalle@atlas.com.co,jefeadministrativomed@atlas.com.co'),
('PROVEEDOR 29',  '3010000029', '60000029', 'mcalle@atlas.com.co,jefeadministrativomed@atlas.com.co'),
('PROVEEDOR 30',  '3010000030', '60000030', 'mcalle@atlas.com.co,jefeadministrativomed@atlas.com.co'),
('PROVEEDOR 31',  '3010000031', '60000031', 'mcalle@atlas.com.co,jefeadministrativomed@atlas.com.co'),
('PROVEEDOR 32',  '3010000032', '60000032', 'mcalle@atlas.com.co,jefeadministrativomed@atlas.com.co'),
('PROVEEDOR 33',  '3010000033', '60000033', 'mupegui@cencozotti.com,driveros@cencozotti.com'),
('PROVEEDOR 34',  '3010000034', '60000034', 'mupegui@cencozotti.com,driveros@cencozotti.com'),
('PROVEEDOR 35',  '3010000035', '60000035', 'mupegui@cencozotti.com,driveros@cencozotti.com'),
('PROVEEDOR 36',  '3010000036', '60000036', 'mupegui@cencozotti.com,driveros@cencozotti.com'),
('PROVEEDOR 37',  '3010000037', '60000037', 'mupegui@cencozotti.com,driveros@cencozotti.com'),
('PROVEEDOR 38',  '3010000038', '60000038', 'mupegui@cencozotti.com,driveros@cencozotti.com'),
-- Encoding corrupto (gestión → gesti??n)
('PROVEEDOR 39',  '3010000039', '60000039', 'gesti??n.administrativa@synapse.com.co'),
('PROVEEDOR 40',  '3010000040', '60000040', 'gesti??n.administrativa@synapse.com.co'),
('PROVEEDOR 41',  '3010000041', '60000041', 'gesti??n.administrativa@synapse.com.co'),
('PROVEEDOR 42',  '3010000042', '60000042', 'gesti??n.administrativa@synapse.com.co'),
('PROVEEDOR 43',  '3010000043', '60000043', 'gesti??n.administrativa@synapse.com.co');

-- Confirmar
SELECT COUNT(*) AS total_filas FROM datos_personales;
