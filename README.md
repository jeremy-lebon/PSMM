# Projet PSMM - Gestion centralisée des erreurs et supervision

## 🎯 Objectif du projet
Le projet **PSMM (Python, Shell, MariaDB, Mail)** a pour but de :
- Collecter et centraliser les logs d’erreurs (FTP, Web, SQL)  
- Archiver les tentatives d’accès invalides (utilisateur/mot de passe incorrect) dans une base MariaDB  
- Automatiser l’envoi de rapports par mail à l’administrateur système  
- Superviser l’état des ressources systèmes (RAM, CPU, Disque)  
- Mettre en place des scripts automatisés pour la maintenance et la surveillance  

L’ensemble des scripts et de la documentation est disponible dans ce dépôt.

---

## 🖥️ Infrastructure mise en place

Quatre **machines virtuelles Debian** ont été créées et configurées :  

| Nom VM          | IP              | Rôle                                      |
|-----------------|----------------|-------------------------------------------|
| `lebon_ftp`     | 192.168.245.161 | Serveur FTP (ProFTPD, gestion des accès)   |
| `lebon_web`     | 192.168.245.163 | Serveur Web (Nginx/Apache, auth basic)    |
| `lebon_mariadb` | 192.168.245.165 | Serveur SQL (MariaDB, stockage des logs)  |
| `lebon_monitor` | 192.168.245.167 | Supervision & scripts Python/Shell        |

---

## 📜 Fonctionnalités principales

- **Scripts Python/Shell** permettant de :
  - Se connecter en SSH aux serveurs (utilisateur `monitor` + clé SSH)
  - Extraire les logs d’erreurs (FTP, SQL, Web)
  - Insérer les données dans MariaDB
  - Envoyer un mail quotidien à l’administrateur système
  - Superviser les ressources systèmes et alerter en cas de dépassement de seuils
  - Automatiser les sauvegardes et mises à jour

- **Sécurité :**
  - Connexion SSH uniquement via clé et utilisateur `monitor` (sudo autorisé)
  - Pas d’accès root direct
  - Authentification sécurisée sur les services (FTP, Web)

---

## 📂 Structure du dépôt

- `documentation PSMM-1/` → Documentation du projet  
- `scripts/` → Scripts Python et Shell pour chaque tâche (ssh_login, ssh_mysql_error, ssh_web_error, monitoring, backup, etc.)  

---

## 🛠️ Technologies utilisées
- **Debian Linux**
- **Python 3**
- **Shell Bash**
- **MariaDB**
- **ProFTPD**
- **Nginx / Apache**
- **Crontab**
- **Mail (Gmail / SMTP)**
- **FileZilla (tests FTP)**

---
## ✅ Compétences mises en œuvre

- **Administration et sécurisation** des infrastructures systèmes  
- Mise en place de **services réseaux** (FTP, Web, SQL)  
- Développement de **scripts d’automatisation** (Python / Bash)  
- **Supervision et alertes systèmes**  
- Gestion de **bases de données et sauvegardes**  
- Notions de **cybersécurité** (authentification, monitoring, alertes)  

---

## 📧 Contact

Projet réalisé dans le cadre de la **formation en administration réseau et système**.  
Pour plus d’informations, consultez la documentation incluse dans le dépôt.
