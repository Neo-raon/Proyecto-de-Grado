-- Base de datos y charset (soporta tildes/emoji)
CREATE DATABASE IF NOT EXISTS bd_Proyecto
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_general_ci;
USE bd_Proyecto;

-- Administrador (como ya lo tienes, con columna 'contraseña')
CREATE TABLE IF NOT EXISTS administrador (
  id INT AUTO_INCREMENT PRIMARY KEY,
  usuario VARCHAR(50) NOT NULL,
  `contraseña` VARCHAR(100) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- administrador
INSERT INTO administrador (usuario, `contraseña`)
SELECT 'admin', '1234'
WHERE NOT EXISTS (SELECT 1 FROM administrador WHERE usuario='admin');

-- Usuarios (añadimos 'ultimo_ingreso' aquí para evitar migraciones en runtime)
CREATE TABLE IF NOT EXISTS usuarios (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nombres      VARCHAR(100) NOT NULL,
  apellidos    VARCHAR(100) NOT NULL,
  email        VARCHAR(120) NOT NULL UNIQUE,
  documento    VARCHAR(50)  NOT NULL UNIQUE,
  especialidad VARCHAR(80)  NOT NULL,
  contrasena   VARCHAR(64)  NOT NULL,          -- SHA-256 hex
  creado_en    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  ultimo_ingreso DATETIME NULL                  -- NUEVO: fecha último login
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;


-- Pacientes (FK a usuarios.id)
CREATE TABLE IF NOT EXISTS pacientes (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nombres         VARCHAR(100) NOT NULL,
  apellidos       VARCHAR(100) NOT NULL,
  email           VARCHAR(120),
  telefono        VARCHAR(30),
  documento       VARCHAR(50)  NOT NULL UNIQUE,
  edad            INT,
  sexo            VARCHAR(20)  NOT NULL,
  nombre_familiar VARCHAR(120),
  usuario_id      INT,                               -- quién lo creó/atiende
  creado_en       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_pac_usuario (usuario_id),
  CONSTRAINT fk_paciente_usuario
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

USE bd_Proyecto;
-- ¿existe la columna?
SELECT COUNT(*) INTO @exists
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME = 'usuarios'
  AND COLUMN_NAME = 'ultimo_ingreso';

-- arma el SQL condicional
SET @ddl = IF(@exists = 0,
  'ALTER TABLE usuarios ADD COLUMN ultimo_ingreso DATETIME NULL AFTER creado_en',
  'SELECT "ultimo_ingreso ya existe"');

-- ejecuta
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;




USE bd_Proyecto;
select* FROM pacientes;
SHOW TABLES;
select* from usuarios;
SELECT contrasena, LENGTH(contrasena) AS largo FROM usuarios LIMIT 5;
UPDATE usuarios
SET contrasena = SHA2('Raoncale', 256)
WHERE id = 1;

DESCRIBE pacientes;
SELECT id, usuario FROM administrador;