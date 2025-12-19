# etl_pipeline.py
"""
ETL Pipeline: Extract from Northwind (SQL + Access) → Transform → Load into DWH
"""
import pandas as pd
import pyodbc
from datetime import datetime
from DatabaseConfig import DatabaseConfig, create_sql_connection


# =============================================================================
# EXTRACT
# =============================================================================

def extract_from_sql_server(table_name: str) -> pd.DataFrame:
    """Extrait une table depuis SQL Server Northwind"""
    print(f"📥 Extraction SQL Server: {table_name}...")
    conn = create_sql_connection(DatabaseConfig.SQL_SOURCE)
    query = f"SELECT * FROM [{table_name}]"
    df = pd.read_sql(query, conn)
    conn.close()
    print(f"   ✓ {len(df)} lignes extraites")
    return df


def extract_from_access(table_name: str) -> pd.DataFrame:
    """Extrait une table depuis Access Northwind"""
    print(f"📥 Extraction Access: {table_name}...")
    access_path = DatabaseConfig.ACCESS_DB_PATH
    conn_str = (
        r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};'
        f'DBQ={access_path};'
    )
    conn = pyodbc.connect(conn_str)
    query = f"SELECT * FROM [{table_name}]"
    df = pd.read_sql(query, conn)
    conn.close()
    print(f"   ✓ {len(df)} lignes extraites")
    return df


def extract_all_sources() -> dict:
    """Extrait toutes les données nécessaires des deux sources"""
    data = {}
    
    # --- SQL Server Northwind ---
    try:
        data['sql_customers'] = extract_from_sql_server('Customers')
        data['sql_employees'] = extract_from_sql_server('Employees')
        data['sql_orders'] = extract_from_sql_server('Orders')
        data['sql_order_details'] = extract_from_sql_server('Order Details')
    except Exception as e:
        print(f"⚠️  Erreur extraction SQL Server: {e}")
        data['sql_customers'] = pd.DataFrame()
        data['sql_employees'] = pd.DataFrame()
        data['sql_orders'] = pd.DataFrame()
        data['sql_order_details'] = pd.DataFrame()
    
    # --- Access Northwind ---
    try:
        data['access_customers'] = extract_from_access('Customers')
        data['access_employees'] = extract_from_access('Employees')
        data['access_orders'] = extract_from_access('Orders')
        data['access_order_details'] = extract_from_access('Order Details')
    except Exception as e:
        print(f"⚠️  Erreur extraction Access: {e}")
        data['access_customers'] = pd.DataFrame()
        data['access_employees'] = pd.DataFrame()
        data['access_orders'] = pd.DataFrame()
        data['access_order_details'] = pd.DataFrame()
    
    return data


# =============================================================================
# TRANSFORM
# =============================================================================

def transform_dim_date(orders_df: pd.DataFrame) -> pd.DataFrame:
    """Génère la dimension Date à partir des dates de commandes"""
    print("🔄 Transformation DimDate...")
    
    # Collecter toutes les dates uniques
    date_cols = ['OrderDate', 'RequiredDate', 'ShippedDate']
    all_dates = set()
    
    for col in date_cols:
        if col in orders_df.columns:
            dates = pd.to_datetime(orders_df[col], errors='coerce').dropna()
            all_dates.update(dates.dt.date)
    
    if not all_dates:
        # Fallback: générer une plage de dates par défaut
        all_dates = pd.date_range('1990-01-01', '2030-12-31', freq='D').date
    
    records = []
    for d in sorted(all_dates):
        dt = pd.Timestamp(d)
        records.append({
            'DateKey': int(dt.strftime('%Y%m%d')),
            'Date': d,
            'Year': dt.year,
            'Quarter': dt.quarter,
            'Month': dt.month,
            'Day': dt.day,
            'MonthName': dt.strftime('%B'),
            'DayOfWeek': dt.strftime('%A'),
            'IsWeekend': 1 if dt.dayofweek >= 5 else 0
        })
    
    df = pd.DataFrame(records)
    print(f"   ✓ {len(df)} dates générées")
    return df


def transform_dim_customer(sql_df: pd.DataFrame, access_df: pd.DataFrame) -> pd.DataFrame:
    """Fusionne et transforme les clients des deux sources"""
    print("🔄 Transformation DimCustomer...")
    
    frames = []
    
    # SQL Server customers
    if not sql_df.empty:
        df_sql = sql_df.copy()
        df_sql['SourceSystem'] = 'SQL_Northwind'
        df_sql = df_sql.rename(columns={
            'CustomerID': 'CustomerID',
            'CompanyName': 'CompanyName',
            'ContactName': 'ContactName',
            'ContactTitle': 'ContactTitle',
            'Address': 'Address',
            'City': 'City',
            'Region': 'Region',
            'PostalCode': 'PostalCode',
            'Country': 'Country',
            'Phone': 'Phone'
        })
        frames.append(df_sql[['CustomerID', 'CompanyName', 'ContactName', 'ContactTitle',
                              'Address', 'City', 'Region', 'PostalCode', 'Country', 'Phone', 'SourceSystem']])
    
    # Access customers
    if not access_df.empty:
        df_acc = access_df.copy()
        df_acc['SourceSystem'] = 'Access_Northwind'
        # Adapter les noms de colonnes Access Northwind 2012
        col_map = {
            'ID': 'CustomerID',
            'Company': 'CompanyName',
            'First Name': 'ContactName',
            'Last Name': 'ContactLastName',
            'Job Title': 'ContactTitle',
            'Business Phone': 'Phone',
            'State/Province': 'Region',
            'ZIP/Postal Code': 'PostalCode',
            'Country/Region': 'Country'
        }
        # Renommer seulement les colonnes qui existent
        df_acc = df_acc.rename(columns={k: v for k, v in col_map.items() if k in df_acc.columns})
        
        # Supprimer les colonnes dupliquées (garder la première)
        df_acc = df_acc.loc[:, ~df_acc.columns.duplicated()]
        
        # S'assurer que les colonnes existent
        for col in ['CustomerID', 'CompanyName', 'ContactName', 'ContactTitle',
                    'Address', 'City', 'Region', 'PostalCode', 'Country', 'Phone']:
            if col not in df_acc.columns:
                df_acc[col] = None
        
        frames.append(df_acc[['CustomerID', 'CompanyName', 'ContactName', 'ContactTitle',
                              'Address', 'City', 'Region', 'PostalCode', 'Country', 'Phone', 'SourceSystem']])
    
    if frames:
        result = pd.concat(frames, ignore_index=True)
        # Convertir CustomerID en string
        result['CustomerID'] = result['CustomerID'].astype(str)
    else:
        result = pd.DataFrame()
    
    print(f"   ✓ {len(result)} clients transformés")
    return result


def transform_dim_employee(sql_df: pd.DataFrame, access_df: pd.DataFrame) -> pd.DataFrame:
    """Fusionne et transforme les employés des deux sources"""
    print("🔄 Transformation DimEmployee...")
    
    frames = []
    
    # SQL Server employees
    if not sql_df.empty:
        df_sql = sql_df.copy()
        df_sql['SourceSystem'] = 'SQL_Northwind'
        frames.append(df_sql[['EmployeeID', 'LastName', 'FirstName', 'Title', 'TitleOfCourtesy',
                              'BirthDate', 'HireDate', 'Address', 'City', 'Region',
                              'PostalCode', 'Country', 'HomePhone', 'ReportsTo', 'SourceSystem']])
    
    # Access employees
    if not access_df.empty:
        df_acc = access_df.copy()
        df_acc['SourceSystem'] = 'Access_Northwind'
        # Adapter les noms de colonnes Access Northwind 2012
        col_map = {
            'ID': 'EmployeeID',
            'Last Name': 'LastName',
            'First Name': 'FirstName',
            'Job Title': 'Title',
            'Business Phone': 'HomePhone',
            'State/Province': 'Region',
            'ZIP/Postal Code': 'PostalCode',
            'Country/Region': 'Country'
        }
        # Renommer seulement les colonnes qui existent
        df_acc = df_acc.rename(columns={k: v for k, v in col_map.items() if k in df_acc.columns})
        
        # Supprimer les colonnes dupliquées (garder la première)
        df_acc = df_acc.loc[:, ~df_acc.columns.duplicated()]
        
        for col in ['EmployeeID', 'LastName', 'FirstName', 'Title', 'TitleOfCourtesy',
                    'BirthDate', 'HireDate', 'Address', 'City', 'Region',
                    'PostalCode', 'Country', 'HomePhone', 'ReportsTo']:
            if col not in df_acc.columns:
                df_acc[col] = None
        
        frames.append(df_acc[['EmployeeID', 'LastName', 'FirstName', 'Title', 'TitleOfCourtesy',
                              'BirthDate', 'HireDate', 'Address', 'City', 'Region',
                              'PostalCode', 'Country', 'HomePhone', 'ReportsTo', 'SourceSystem']])
    
    if frames:
        result = pd.concat(frames, ignore_index=True)
    else:
        result = pd.DataFrame()
    
    print(f"   ✓ {len(result)} employés transformés")
    return result


def normalize_access_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise les noms de colonnes Access (espaces -> camelCase)"""
    col_map = {
        'Order ID': 'OrderID',
        'Customer ID': 'CustomerID',
        'Employee ID': 'EmployeeID',
        'Order Date': 'OrderDate',
        'Required Date': 'RequiredDate',
        'Shipped Date': 'ShippedDate',
        'Ship Via': 'ShipVia',
        'Ship Name': 'ShipName',
        'Ship Address': 'ShipAddress',
        'Ship City': 'ShipCity',
        'Ship State/Province': 'ShipRegion',
        'Ship ZIP/Postal Code': 'ShipPostalCode',
        'Ship Country/Region': 'ShipCountry',
        'Shipping Fee': 'Freight',
        'Product ID': 'ProductID',
        'Unit Price': 'UnitPrice',
    }
    # Renommer et supprimer les doublons
    renamed = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    # Si 'ID' existe et pas encore de 'OrderID', utiliser ID
    if 'ID' in renamed.columns and 'OrderID' not in renamed.columns:
        renamed = renamed.rename(columns={'ID': 'OrderID'})
    # Supprimer colonnes dupliquées
    return renamed.loc[:, ~renamed.columns.duplicated()]


def transform_fact_orders(orders_df: pd.DataFrame, order_details_df: pd.DataFrame,
                          dim_customer: pd.DataFrame, dim_employee: pd.DataFrame,
                          source_system: str) -> pd.DataFrame:
    """Transforme les commandes en faits avec clés surrogate"""
    print(f"🔄 Transformation FactOrders ({source_system})...")
    
    if orders_df.empty:
        return pd.DataFrame()
    
    df = orders_df.copy()
    
    # Normaliser les colonnes Access
    if 'Access' in source_system:
        df = normalize_access_columns(df)
    
    # Supprimer colonnes dupliquées
    df = df.loc[:, ~df.columns.duplicated()]
    
    df['SourceSystem'] = source_system
    
    # Calculer le montant total par commande
    if not order_details_df.empty:
        # Adapter les noms de colonnes
        details = order_details_df.copy()
        if 'Access' in source_system:
            details = normalize_access_columns(details)
        # Supprimer colonnes dupliquées
        details = details.loc[:, ~details.columns.duplicated()]
        
        if 'UnitPrice' in details.columns and 'Quantity' in details.columns:
            details['LineTotal'] = details['UnitPrice'] * details['Quantity']
            if 'Discount' in details.columns:
                details['LineTotal'] = details['LineTotal'] * (1 - details['Discount'])
            totals = details.groupby('OrderID')['LineTotal'].sum().reset_index()
            totals.columns = ['OrderID', 'TotalAmount']
            df = df.merge(totals, on='OrderID', how='left')
        else:
            df['TotalAmount'] = None
    else:
        df['TotalAmount'] = None
    
    # Convertir dates en DateKey (YYYYMMDD)
    for col, key_col in [('OrderDate', 'OrderDateKey'),
                         ('RequiredDate', 'RequiredDateKey'),
                         ('ShippedDate', 'ShippedDateKey')]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
            df[key_col] = df[col].apply(lambda x: int(x.strftime('%Y%m%d')) if pd.notna(x) else None)
        else:
            df[key_col] = None
    
    # Calculer IsDelivered et DeliveryDelayDays
    if 'ShippedDate' in df.columns and 'RequiredDate' in df.columns:
        df['IsDelivered'] = df['ShippedDate'].notna().astype(int)
        df['DeliveryDelayDays'] = (df['ShippedDate'] - df['RequiredDate']).dt.days
    else:
        df['IsDelivered'] = 0
        df['DeliveryDelayDays'] = None
    
    # Mapper CustomerID vers CustomerKey
    if not dim_customer.empty:
        cust_map = dim_customer[dim_customer['SourceSystem'] == source_system][['CustomerID']].reset_index()
        cust_map.columns = ['CustomerKey', 'CustomerID']
        cust_map['CustomerKey'] = cust_map['CustomerKey'] + 1  # IDENTITY starts at 1
        cust_map['CustomerID'] = cust_map['CustomerID'].astype(str)
        df['CustomerID'] = df['CustomerID'].astype(str)
        df = df.merge(cust_map, on='CustomerID', how='left')
    else:
        df['CustomerKey'] = None
    
    # Mapper EmployeeID vers EmployeeKey
    if not dim_employee.empty:
        emp_map = dim_employee[dim_employee['SourceSystem'] == source_system][['EmployeeID']].reset_index()
        emp_map.columns = ['EmployeeKey', 'EmployeeID']
        emp_map['EmployeeKey'] = emp_map['EmployeeKey'] + 1
        df = df.merge(emp_map, on='EmployeeID', how='left')
    else:
        df['EmployeeKey'] = None
    
    # Sélectionner les colonnes finales
    result_cols = ['OrderID', 'CustomerKey', 'EmployeeKey', 'OrderDateKey', 'RequiredDateKey',
                   'ShippedDateKey', 'OrderDate', 'RequiredDate', 'ShippedDate', 'ShipVia',
                   'Freight', 'ShipName', 'ShipAddress', 'ShipCity', 'ShipRegion',
                   'ShipPostalCode', 'ShipCountry', 'IsDelivered', 'DeliveryDelayDays',
                   'TotalAmount', 'SourceSystem']
    
    for col in result_cols:
        if col not in df.columns:
            df[col] = None
    
    result = df[result_cols]
    print(f"   ✓ {len(result)} commandes transformées")
    return result


# =============================================================================
# LOAD
# =============================================================================

def _clean_value(val):
    """Convertit les valeurs pandas NaN/NaT en None pour pyodbc"""
    if pd.isna(val):
        return None
    return val


def load_dim_date(df: pd.DataFrame):
    """Charge DimDate dans le DWH"""
    print("📤 Chargement DimDate...")
    if df.empty:
        print("   ⚠️ Aucune donnée à charger")
        return
    
    conn = create_sql_connection(DatabaseConfig.DW_SERVER)
    cursor = conn.cursor()
    
    # Utiliser MERGE pour éviter les doublons
    for _, row in df.iterrows():
        cursor.execute("""
            IF NOT EXISTS (SELECT 1 FROM DimDate WHERE DateKey = ?)
            INSERT INTO DimDate (DateKey, Date, Year, Quarter, Month, Day, MonthName, DayOfWeek, IsWeekend)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, row['DateKey'], row['DateKey'], row['Date'], row['Year'], row['Quarter'],
             row['Month'], row['Day'], row['MonthName'], row['DayOfWeek'], row['IsWeekend'])
    
    conn.commit()
    cursor.close()
    conn.close()
    print(f"   ✓ {len(df)} dates chargées")


def load_dim_customer(df: pd.DataFrame):
    """Charge DimCustomer dans le DWH"""
    print("📤 Chargement DimCustomer...")
    if df.empty:
        print("   ⚠️ Aucune donnée à charger")
        return
    
    conn = create_sql_connection(DatabaseConfig.DW_SERVER)
    cursor = conn.cursor()
    
    # Vider et recharger (SCD Type 1 simplifié)
    cursor.execute("DELETE FROM FactOrders")  # FK constraint
    cursor.execute("DELETE FROM DimCustomer")
    cursor.execute("DBCC CHECKIDENT ('DimCustomer', RESEED, 0)")
    
    for _, row in df.iterrows():
        cursor.execute("""
            INSERT INTO DimCustomer (CustomerID, CompanyName, ContactName, ContactTitle,
                                     Address, City, Region, PostalCode, Country, Phone, SourceSystem)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, _clean_value(row['CustomerID']), _clean_value(row['CompanyName']), 
             _clean_value(row['ContactName']), _clean_value(row['ContactTitle']),
             _clean_value(row['Address']), _clean_value(row['City']), 
             _clean_value(row['Region']), _clean_value(row['PostalCode']),
             _clean_value(row['Country']), _clean_value(row['Phone']), 
             _clean_value(row['SourceSystem']))
    
    conn.commit()
    cursor.close()
    conn.close()
    print(f"   ✓ {len(df)} clients chargés")


def load_dim_employee(df: pd.DataFrame):
    """Charge DimEmployee dans le DWH"""
    print("📤 Chargement DimEmployee...")
    if df.empty:
        print("   ⚠️ Aucune donnée à charger")
        return
    
    conn = create_sql_connection(DatabaseConfig.DW_SERVER)
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM FactOrders")  # FK constraint
    cursor.execute("DELETE FROM DimEmployee")
    cursor.execute("DBCC CHECKIDENT ('DimEmployee', RESEED, 0)")
    
    for _, row in df.iterrows():
        cursor.execute("""
            INSERT INTO DimEmployee (EmployeeID, LastName, FirstName, Title, TitleOfCourtesy,
                                     BirthDate, HireDate, Address, City, Region, PostalCode,
                                     Country, HomePhone, ReportsTo, SourceSystem)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, _clean_value(row['EmployeeID']), _clean_value(row['LastName']), 
             _clean_value(row['FirstName']), _clean_value(row['Title']),
             _clean_value(row['TitleOfCourtesy']), _clean_value(row['BirthDate']), 
             _clean_value(row['HireDate']), _clean_value(row['Address']),
             _clean_value(row['City']), _clean_value(row['Region']), 
             _clean_value(row['PostalCode']), _clean_value(row['Country']),
             _clean_value(row['HomePhone']), _clean_value(row['ReportsTo']), 
             _clean_value(row['SourceSystem']))
    
    conn.commit()
    cursor.close()
    conn.close()
    print(f"   ✓ {len(df)} employés chargés")


def load_fact_orders(df: pd.DataFrame):
    """Charge FactOrders dans le DWH"""
    print("📤 Chargement FactOrders...")
    if df.empty:
        print("   ⚠️ Aucune donnée à charger")
        return
    
    conn = create_sql_connection(DatabaseConfig.DW_SERVER)
    cursor = conn.cursor()
    
    # Vider les faits existants
    cursor.execute("DELETE FROM FactOrders")
    cursor.execute("DBCC CHECKIDENT ('FactOrders', RESEED, 0)")
    
    loaded = 0
    skipped = 0
    
    for _, row in df.iterrows():
        # Vérifier que les clés existent
        if pd.isna(row['CustomerKey']) or pd.isna(row['EmployeeKey']) or pd.isna(row['OrderDateKey']):
            skipped += 1
            continue
        
        try:
            cursor.execute("""
                INSERT INTO FactOrders (OrderID, CustomerKey, EmployeeKey, OrderDateKey,
                                        RequiredDateKey, ShippedDateKey, OrderDate, RequiredDate,
                                        ShippedDate, ShipVia, Freight, ShipName, ShipAddress,
                                        ShipCity, ShipRegion, ShipPostalCode, ShipCountry,
                                        IsDelivered, DeliveryDelayDays, TotalAmount, SourceSystem)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, int(row['OrderID']), int(row['CustomerKey']), int(row['EmployeeKey']),
                 int(row['OrderDateKey']),
                 int(row['RequiredDateKey']) if pd.notna(row['RequiredDateKey']) else None,
                 int(row['ShippedDateKey']) if pd.notna(row['ShippedDateKey']) else None,
                 _clean_value(row['OrderDate']), _clean_value(row['RequiredDate']), 
                 _clean_value(row['ShippedDate']),
                 _clean_value(row['ShipVia']), _clean_value(row['Freight']), 
                 _clean_value(row['ShipName']), _clean_value(row['ShipAddress']),
                 _clean_value(row['ShipCity']), _clean_value(row['ShipRegion']), 
                 _clean_value(row['ShipPostalCode']), _clean_value(row['ShipCountry']),
                 _clean_value(row['IsDelivered']), _clean_value(row['DeliveryDelayDays']), 
                 _clean_value(row['TotalAmount']), _clean_value(row['SourceSystem']))
            loaded += 1
        except Exception as e:
            skipped += 1
            print(f"   ⚠️ Erreur ligne {row['OrderID']}: {e}")
    
    conn.commit()
    cursor.close()
    conn.close()
    print(f"   ✓ {loaded} commandes chargées, {skipped} ignorées")


# =============================================================================
# MAIN ETL ORCHESTRATION
# =============================================================================

def run_etl():
    """Exécute le pipeline ETL complet"""
    print("=" * 60)
    print("🚀 Démarrage du pipeline ETL")
    print(f"   Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # === EXTRACT ===
    print("\n" + "=" * 60)
    print("PHASE 1: EXTRACTION")
    print("=" * 60)
    data = extract_all_sources()
    
    # === TRANSFORM ===
    print("\n" + "=" * 60)
    print("PHASE 2: TRANSFORMATION")
    print("=" * 60)
    
    # Normaliser les colonnes Access AVANT de combiner pour DimDate
    access_orders_normalized = data.get('access_orders', pd.DataFrame()).copy()
    if not access_orders_normalized.empty:
        access_orders_normalized = normalize_access_columns(access_orders_normalized)
        access_orders_normalized = access_orders_normalized.loc[:, ~access_orders_normalized.columns.duplicated()]
    
    # Combiner les commandes pour générer DimDate
    all_orders = pd.concat([
        data.get('sql_orders', pd.DataFrame()),
        access_orders_normalized
    ], ignore_index=True)
    
    dim_date = transform_dim_date(all_orders)
    dim_customer = transform_dim_customer(
        data.get('sql_customers', pd.DataFrame()),
        data.get('access_customers', pd.DataFrame())
    )
    dim_employee = transform_dim_employee(
        data.get('sql_employees', pd.DataFrame()),
        data.get('access_employees', pd.DataFrame())
    )
    
    # Transformer les faits pour chaque source
    fact_sql = transform_fact_orders(
        data.get('sql_orders', pd.DataFrame()),
        data.get('sql_order_details', pd.DataFrame()),
        dim_customer, dim_employee, 'SQL_Northwind'
    )
    fact_access = transform_fact_orders(
        data.get('access_orders', pd.DataFrame()),
        data.get('access_order_details', pd.DataFrame()),
        dim_customer, dim_employee, 'Access_Northwind'
    )
    fact_orders = pd.concat([fact_sql, fact_access], ignore_index=True)
    
    # === LOAD ===
    print("\n" + "=" * 60)
    print("PHASE 3: CHARGEMENT")
    print("=" * 60)
    
    load_dim_date(dim_date)
    load_dim_customer(dim_customer)
    load_dim_employee(dim_employee)
    load_fact_orders(fact_orders)
    
    # === SUMMARY ===
    print("\n" + "=" * 60)
    print("✅ ETL TERMINÉ AVEC SUCCÈS")
    print("=" * 60)
    print(f"   DimDate:     {len(dim_date)} lignes")
    print(f"   DimCustomer: {len(dim_customer)} lignes")
    print(f"   DimEmployee: {len(dim_employee)} lignes")
    print(f"   FactOrders:  {len(fact_orders)} lignes")
    print("=" * 60)


if __name__ == "__main__":
    run_etl()
