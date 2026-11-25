-- =====================================================================
-- CS 4750 Project (Lite) - Milestone 2
-- 00_setup.sql : database setup
--
-- Skip the CREATE DATABASE line if your host already gave you a database
-- (e.g. the CS department server); just USE that database instead.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS lite_db;
USE lite_db;

-- Optional: a least-privilege account for the web app to connect with.
-- CREATE USER 'lite_app'@'%' IDENTIFIED BY 'choose-a-strong-password';
-- GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON lite_db.* TO 'lite_app'@'%';
