CREATE DATABASE IF NOT EXISTS bd_Proyecto;
USE bd_Proyecto;

CREATE TABLE IF NOT EXISTS administrador (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario VARCHAR(50) NOT NULL,
    contraseña VARCHAR(100) NOT NULL
);
INSERT INTO administrador (usuario, contraseña)
VALUES ('admin', '1234');

