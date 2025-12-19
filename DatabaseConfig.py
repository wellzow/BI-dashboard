# config.py
import pyodbc
import pandas as pd
from sqlalchemy import create_engine
import warnings
warnings.filterwarnings('ignore')

class DatabaseConfig:
    # Paramètres SQL Server Northwind (source) — désactivé si serveur inaccessible
    # Mettre le bon nom de serveur si tu as Northwind sur SQL Server
    SQL_SOURCE = {
        'driver': '{ODBC Driver 18 for SQL Server}',
        'server': 'DESKTOP-JLHVV0O\\SQLEXPRESS',  # Même serveur que DW si Northwind y est
        'database': 'Northwind',
        'trusted_connection': 'yes',
        # 'username': '', 'password': ''  # si auth SQL Server
    }

    # Paramètres SQL Server Data Warehouse (destination)
    DW_SERVER = {
        'driver': '{ODBC Driver 18 for SQL Server}',
        'server': 'DESKTOP-JLHVV0O\\SQLEXPRESS',  # À adapter
        'database': 'DWH',
        'trusted_connection': 'yes'
    }
    
    # Configuration Access (si nécessaire)
    ACCESS_DB_PATH = r'C:\Users\azro\Downloads\Northwind 2012.accdb'  # À adapter

def create_sql_connection(config_dict: dict | None = None, autocommit: bool = False):
    """Crée une connexion pyodbc à SQL Server en utilisant le dictionnaire de config fourni.
    Paramètres:
      - config_dict: dictionnaire de connexion (driver, server, database, ...)
      - autocommit: True pour des commandes DDL comme CREATE DATABASE
    """
    cfg = (config_dict or DatabaseConfig.DW_SERVER).copy()

    parts = [
        f"DRIVER={cfg['driver']}",
        f"SERVER={cfg['server']}",
        f"DATABASE={cfg['database']}"
    ]

    if str(cfg.get('trusted_connection', 'yes')).lower() in ('yes', 'true', '1'):
        parts.append('Trusted_Connection=yes')
    else:
        if not cfg.get('username') or not cfg.get('password'):
            raise ValueError("UID/PWD requis si Trusted_Connection=no")
        parts.append(f"UID={cfg['username']}")
        parts.append(f"PWD={cfg['password']}")

    # Driver 18 impose Encrypt=yes par défaut; on peut approuver le certificat local
    if 'ODBC Driver 18' in cfg['driver']:
        parts.append('Encrypt=yes')
        parts.append('TrustServerCertificate=yes')

    conn_str = ";".join(parts) + ";"
    return pyodbc.connect(conn_str, autocommit=autocommit)

def create_datawere_connection():
    # Compat: orthographe d'origine conservée.
    return create_sql_connection(DatabaseConfig.DW_SERVER)

def create_sqlalchemy_engine(config_dict):
    """Crée un engine SQLAlchemy"""
    conn_str = f"mssql+pyodbc://DESKTOP-PT9IUSD\\MYSERVERR/NEWW?" \
               f"driver=SQL+Server&trusted_connection=yes"
    return create_engine(conn_str) 

