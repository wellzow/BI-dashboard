import pyodbc
from DatabaseConfig import DatabaseConfig, create_sql_connection


def show_environment():
    print("=== pyodbc / Drivers ===")
    print("pyodbc:", pyodbc.version)
    print("Drivers installed:")
    for d in pyodbc.drivers():
        print(" -", d)
    print()


def try_connect(cfg: dict, label: str):
    print(f"=== Test connexion: {label} ===")
    try:
        conn = create_sql_connection(cfg)
        cur = conn.cursor()
        cur.execute("SELECT @@SERVERNAME AS server_name, @@VERSION AS version")
        row = cur.fetchone()
        print("OK -> server:", row.server_name)
        print("Version:")
        print(row.version)
        cur.close()
        conn.close()
    except Exception as e:
        print("ECHEC ->", e)
    print()


def main():
    show_environment()

    # 1) Test connexion sur 'master' (ne dépend pas de l'existence de la base DW)
    cfg_master = DatabaseConfig.DW_SERVER.copy()
    cfg_master['database'] = 'master'
    try_connect(cfg_master, "Instance (base=master)")

    # 2) Test connexion sur la base DW déclarée
    try_connect(DatabaseConfig.DW_SERVER, f"Base DW: {DatabaseConfig.DW_SERVER['database']}")


if __name__ == "__main__":
    main()
