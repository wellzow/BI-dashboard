from DatabaseConfig import DatabaseConfig, create_sql_connection


def connect_sql_server(database: str | None = None):
    cfg = DatabaseConfig.DW_SERVER.copy()
    if database:
        cfg["database"] = database
    return create_sql_connection(cfg)


def connect_data_werehouse():
    # Garder l'orthographe pour compatibilité avec l'appel existant.
    return connect_sql_server(DatabaseConfig.DW_SERVER["database"])