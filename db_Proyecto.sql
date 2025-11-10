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

-- 0) Asegura que 'tamizajes' exista (no cambia nada si ya existe)
CREATE TABLE IF NOT EXISTS tamizajes (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  documento    VARCHAR(50)  NOT NULL,
  ojo          VARCHAR(16),
  diagnosis    VARCHAR(100),
  proba        DOUBLE,
  I            DOUBLE, S DOUBLE, N DOUBLE, T DOUBLE,
  cumplimiento DOUBLE,
  panel_img    VARCHAR(255),
  bar_img      VARCHAR(255),
  pdf_path     VARCHAR(255),
  ts           BIGINT,
  creado_en    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 1) Alinear tipos/longitudes a lo que necesitas
-- documento -> VARCHAR(50)
SET @need_doc := (
  SELECT IF(COLUMN_TYPE='varchar(50)', 0, 1)
  FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tamizajes' AND COLUMN_NAME = 'documento'
);
SET @sql := IF(@need_doc=1, 'ALTER TABLE tamizajes MODIFY documento VARCHAR(50) NOT NULL', 'SELECT 1');
PREPARE s FROM @sql; EXECUTE s; DEALLOCATE PREPARE s;

-- diagnosis -> VARCHAR(100) (si hoy es VARCHAR(32) lo ampliamos)
SET @need_diag := (
  SELECT IF(LOCATE('varchar', COLUMN_TYPE) AND CAST(SUBSTRING_INDEX(SUBSTRING_INDEX(COLUMN_TYPE,'(', -1),')',1) AS UNSIGNED) >= 100, 0, 1)
  FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tamizajes' AND COLUMN_NAME = 'diagnosis'
);
SET @sql := IF(@need_diag=1, 'ALTER TABLE tamizajes MODIFY diagnosis VARCHAR(100)', 'SELECT 1');
PREPARE s FROM @sql; EXECUTE s; DEALLOCATE PREPARE s;

-- panel_img / bar_img -> VARCHAR(255) (si hoy son TEXT, se acortan a 255)
SET @need_panel := (
  SELECT IF(COLUMN_TYPE='varchar(255)', 0, 1)
  FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tamizajes' AND COLUMN_NAME = 'panel_img'
);
SET @sql := IF(@need_panel=1, 'ALTER TABLE tamizajes MODIFY panel_img VARCHAR(255)', 'SELECT 1');
PREPARE s FROM @sql; EXECUTE s; DEALLOCATE PREPARE s;

SET @need_bar := (
  SELECT IF(COLUMN_TYPE='varchar(255)', 0, 1)
  FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tamizajes' AND COLUMN_NAME = 'bar_img'
);
SET @sql := IF(@need_bar=1, 'ALTER TABLE tamizajes MODIFY bar_img VARCHAR(255)', 'SELECT 1');
PREPARE s FROM @sql; EXECUTE s; DEALLOCATE PREPARE s;

-- 2) Agregar pdf_path si no existe
SET @has_pdf := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tamizajes' AND COLUMN_NAME = 'pdf_path'
);
SET @sql := IF(@has_pdf=0, 'ALTER TABLE tamizajes ADD COLUMN pdf_path VARCHAR(255) NULL AFTER bar_img', 'SELECT 1');
PREPARE s FROM @sql; EXECUTE s; DEALLOCATE PREPARE s;

-- 3) Índice por documento (para consultas por paciente)
SET @has_idx := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tamizajes' AND INDEX_NAME = 'idx_tam_doc'
);
SET @sql := IF(@has_idx=0, 'CREATE INDEX idx_tam_doc ON tamizajes(documento)', 'SELECT 1');
PREPARE s FROM @sql; EXECUTE s; DEALLOCATE PREPARE s;

-- 4) Rehacer FK con CASCADE (si ya existe sin cascade, la reemplazamos)
-- 4a) ¿existe la FK llamada fk_tamiz_paciente?
SET @has_fk := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = DATABASE()
    AND CONSTRAINT_NAME = 'fk_tamiz_paciente'
    AND TABLE_NAME = 'tamizajes'
);
-- 4b) Si existe, la borramos
SET @sql := IF(@has_fk=1, 'ALTER TABLE tamizajes DROP FOREIGN KEY fk_tamiz_paciente', 'SELECT 1');
PREPARE s FROM @sql; EXECUTE s; DEALLOCATE PREPARE s;

-- 4c) Creamos la FK con ON DELETE/UPDATE CASCADE
ALTER TABLE tamizajes
  ADD CONSTRAINT fk_tamiz_paciente
  FOREIGN KEY (documento) REFERENCES pacientes(documento)
  ON DELETE CASCADE
  ON UPDATE CASCADE;


CREATE TABLE IF NOT EXISTS observaciones (
  id INT AUTO_INCREMENT PRIMARY KEY,
  tamizaje_id INT NOT NULL,
  texto TEXT,
  CONSTRAINT fk_obs_tamiz FOREIGN KEY (tamizaje_id) REFERENCES tamizajes(id) ON DELETE CASCADE
);



-- ejecuta
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;




USE bd_Proyecto;
select* FROM tamizajes;

SHOW TABLES;
select* from usuarios;
SELECT contrasena, LENGTH(contrasena) AS largo FROM usuarios LIMIT 5;
UPDATE usuarios
SET contrasena = SHA2('Raoncale', 256)
WHERE id = 1;

DESCRIBE pacientes;
SELECT id, usuario FROM administrador;