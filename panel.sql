-- MySQL dump 10.13  Distrib 8.0.19, for Win64 (x86_64)
--
-- Host: localhost    Database: panel_factufacil
-- ------------------------------------------------------
-- Server version	12.0.2-MariaDB

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `cliente`
--

DROP TABLE IF EXISTS `cliente`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `cliente` (
  `cuit` varchar(11) NOT NULL,
  `razon_social` varchar(200) NOT NULL,
  `activo` tinyint(1) NOT NULL,
  `mora` tinyint(1) NOT NULL,
  `override_manual` tinyint(1) NOT NULL DEFAULT 0,
  `email` varchar(100) DEFAULT NULL,
  `telefono` varchar(30) DEFAULT NULL,
  `fecha_vencimiento` date DEFAULT NULL,
  `observaciones` text DEFAULT NULL,
  `notas_privadas` text DEFAULT NULL,
  `creado_en` datetime NOT NULL,
  `actualizado_en` datetime NOT NULL,
  PRIMARY KEY (`cuit`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `cliente`
--

LOCK TABLES `cliente` WRITE;
/*!40000 ALTER TABLE `cliente` DISABLE KEYS */;
INSERT INTO `cliente` VALUES ('20203852100','Ré Pablo Gustavo',1,0,0,'cliente@ejemplo.com','336-4537093','2027-08-10','Cliente al dia',NULL,'2026-05-05 12:47:33','2026-05-06 15:43:45'),('20278626181','Di Marco Favio',1,0,0,'cliente@ejemplo.com','336-4537093','2026-12-31','Cliente al día',NULL,'2026-05-05 12:47:33','2026-05-05 12:47:33'),('20291687297','Schiro Diego Raul',1,0,0,'cliente@ejemplo.com','341-1234567','2026-12-31','Cliente al día',NULL,'2026-05-05 12:47:33','2026-05-05 12:47:33'),('20292618310','Carnave Hernan',1,0,0,'cliente@ejemplo.com','341-1234567','2026-12-31','Cliente al día',NULL,'2026-05-05 12:47:33','2026-05-05 12:47:33'),('27333429433','Carnave Noelia',1,0,0,'cliente@ejemplo.com','341-1234567','2026-12-31','Cliente al día',NULL,'2026-05-05 12:47:33','2026-05-05 12:47:33'),('30716000695','Siamotre srl  LAKAPP',1,0,0,NULL,NULL,NULL,'Dir.: Av. Lagomarsino 469 Pilar   Pto.Vta.: 5\r\npara entrar es:\r\nKapp Gonzalo 20-39981681-6\r\nclave: Gonzalo2025',NULL,'2026-05-05 12:47:33','2026-05-05 12:47:33');
/*!40000 ALTER TABLE `cliente` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `log_cambio`
--

DROP TABLE IF EXISTS `log_cambio`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `log_cambio` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `cuit` varchar(11) DEFAULT NULL,
  `razon_social` varchar(200) NOT NULL,
  `fecha` datetime NOT NULL,
  `accion` varchar(50) NOT NULL,
  `detalle` text DEFAULT NULL,
  `valor_anterior` text DEFAULT NULL,
  `valor_nuevo` text DEFAULT NULL,
  `usuario` varchar(50) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_log_cambio_fecha` (`fecha`),
  KEY `ix_log_cambio_cuit` (`cuit`)
) ENGINE=InnoDB AUTO_INCREMENT=17 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `log_cambio`
--

LOCK TABLES `log_cambio` WRITE;
/*!40000 ALTER TABLE `log_cambio` DISABLE KEYS */;
INSERT INTO `log_cambio` VALUES (1,'30716000695','Siamotre srl  LAKAPP','2026-05-05 09:44:27','Edicion datos','observaciones: \'Cliente al día   \r\npara entrar es:\r\nKapp Gonzalo 20-39981681-6\r\nclave: Gonzalo2025\' -> \'Dir.: Av. Lagomarsino 469 Pilar   Pto.Vta.: 5\r\npara entrar es:\r\nKapp Gonzalo 20-39981681-6\r\nclave: Gonzalo2025\'',NULL,NULL,'admin'),(2,'30716000695','Siamotre srl','2026-05-04 20:45:32','Alta cliente','Vencimiento: sin fecha',NULL,NULL,'admin'),(3,'20278626181','Di Marco Favio','2026-05-04 14:23:16','Cambio estado',NULL,'mora','activa','admin'),(4,'20278626181','Di Marco Favio','2026-05-04 14:20:02','Cambio estado',NULL,'activa','mora','admin'),(5,'20278626181','Di Marco Favio','2026-05-04 14:19:00','Cambio estado',NULL,'mora','activa','admin'),(6,'20278626181','Di Marco Favio','2026-05-04 14:18:38','Cambio estado',NULL,'activa','mora','admin'),(7,'20203852100','Ré Pablo Gustavo','2026-05-06 00:05:56','Edicion datos','fecha_vencimiento: \'2026-12-31\' -> \'2026-03-10\'',NULL,NULL,'admin'),(8,'20203852100','Ré Pablo Gustavo','2026-05-06 00:06:23','Cambio estado',NULL,'activa','bloqueada','admin'),(9,'20203852100','Ré Pablo Gustavo','2026-05-06 00:10:09','Cambio estado',NULL,'bloqueada','activa','admin'),(10,'20203852100','Ré Pablo Gustavo','2026-05-06 15:01:48','Bloqueo automatico','Bloqueo automatico (>= 55 dias vencido)','activo=True, mora=False','activo=False, mora=False','admin'),(11,'20203852100','Ré Pablo Gustavo','2026-05-06 15:20:11','Cambio estado',NULL,'bloqueada','mora','admin'),(12,'20203852100','Ré Pablo Gustavo','2026-05-06 15:22:16','Cambio estado',NULL,'mora','activa','admin'),(13,'20203852100','Ré Pablo Gustavo','2026-05-06 15:24:09','Bloqueo automatico','Bloqueo automatico (>= 55 dias vencido)','activo=True, mora=False','activo=False, mora=False','api_consulta'),(14,'20203852100','Ré Pablo Gustavo','2026-05-06 15:35:51','Edicion datos','fecha_vencimiento: \'2026-03-10\' -> \'2026-08-30\'',NULL,NULL,'admin'),(15,'20203852100','Ré Pablo Gustavo','2026-05-06 15:37:09','Cambio estado',NULL,'bloqueada','activa','admin'),(16,'20203852100','Ré Pablo Gustavo','2026-05-06 15:43:45','Renovacion','+12 mes(es)','2026-08-30','2027-08-10','admin');
/*!40000 ALTER TABLE `log_cambio` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Dumping routines for database 'panel_factufacil'
--
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-05-07  8:10:47
