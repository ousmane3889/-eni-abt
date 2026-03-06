-- Création de la base de données ENI Auth
-- Exécution : mysql -u root -p < database/init.sql
-- Ou ouvrir ce fichier dans MySQL Workbench / phpMyAdmin

CREATE DATABASE IF NOT EXISTS eni_auth
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE eni_auth;

-- Affichage de confirmation
SELECT 'Base eni_auth créée avec succès (utf8mb4).' AS message;
