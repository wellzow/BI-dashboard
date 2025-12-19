# Rapport détaillé — Projet BI Dashboard (Northwind → DWH → ETL → Dashboard)

**Date**: 19 décembre 2025  
**Périmètre**: analyse technique détaillée des fichiers Python du projet, depuis la configuration/connexion aux bases de données, la création du schéma du Data Warehouse, l’exécution de l’ETL, jusqu’aux dashboards (HTML Plotly et Dash interactif).

---

## 1) Résumé exécutif

Ce projet met en place une chaîne BI complète autour de la base d’exemple **Northwind** en combinant :

- **Deux sources de données**:
  - Northwind sur **SQL Server** (source `SQL_SOURCE`)
  - Northwind sur **Microsoft Access** (fichier `.accdb`)
- **Une base de destination DWH** sur SQL Server (base `DWH`) avec un schéma dimensionnel simple.
- **Un pipeline ETL** (Extract → Transform → Load) écrit en Python et basé sur `pandas` + `pyodbc`.
- **Deux modes de dashboarding**:
  - Un dashboard **HTML statique** généré avec Plotly (`dashboard.py`).
  - Une application **Dash interactive** (filtres, callbacks, graphiques et tableaux) (`dashboard_app.py`).

Le projet est organisé en scripts (pas encore en packages), et l’exécution suit typiquement l’ordre :

1. Vérifier la connectivité (drivers ODBC, accès à SQL Server) → `test_db_connection.py`
2. Créer la base `DWH` + schéma (tables et index) → `create_database.py`
3. Exécuter l’ETL pour remplir `DimDate`, `DimCustomer`, `DimEmployee`, `FactOrders` → `etl_pipeline.py`
4. Lancer un dashboard (HTML ou Dash) qui lit `FactOrders` et ses dimensions → `dashboard.py` ou `dashboard_app.py`

---

## 2) Prérequis & environnement d’exécution

### 2.1 Dépendances Python
Le projet utilise principalement :

- `pyodbc` : connexion aux bases SQL Server et Access.
- `pandas` : lecture SQL (`read_sql`) et transformations.
- `sqlalchemy` : présent dans la config (création d’engine), mais pas utilisé dans le pipeline principal.
- `plotly` : visualisation (figures).
- `dash` : application web interactive.

### 2.2 Prérequis ODBC
Deux drivers sont requis selon les sources :

1. **ODBC Driver 18 for SQL Server** (ou équivalent) — pour SQL Server.
2. **Microsoft Access Driver (*.mdb, *.accdb)** — pour Access.

Le script [test_db_connection.py](test_db_connection.py) liste les drivers installés via `pyodbc.drivers()`.

### 2.3 Hypothèses d’authentification
La configuration par défaut utilise `Trusted_Connection=yes` (auth Windows). Si vous basculez vers une authent SQL (login/mot de passe), il faut compléter `username` et `password` et définir `trusted_connection` à `no`.

---

## 3) Vue d’ensemble des données

### 3.1 Sources
- **SQL Server Northwind** : extraction depuis des tables (`Customers`, `Employees`, `Orders`, `Order Details`).
- **Access Northwind** : extraction des mêmes concepts, avec noms de colonnes pouvant être différents (et parfois avec espaces).

### 3.2 Modèle DWH
Le DWH cible un schéma en étoile simple :

- `DimDate` : dimension date (clé `DateKey` au format `YYYYMMDD`).
- `DimCustomer` : dimension client (surrogate key `CustomerKey`).
- `DimEmployee` : dimension employé (surrogate key `EmployeeKey`).
- `FactOrders` : faits des commandes.

L’ETL fusionne les deux sources (SQL + Access) dans des dimensions communes, et conserve une colonne `SourceSystem` pour tracer l’origine.

---

## 4) Analyse fichier par fichier (du bas niveau au haut niveau)

### 4.1 Configuration et connexions — [DatabaseConfig.py](DatabaseConfig.py)

#### 4.1.1 Objectif du fichier
Ce fichier centralise :

- Les paramètres de connexion vers SQL Server (source + DWH).
- Le chemin du fichier Access.
- Des fonctions utilitaires de création de connexion.

Il joue le rôle d’un “module de configuration” + “factory de connexions”.

#### 4.1.2 Classe `DatabaseConfig`
La classe contient trois blocs de configuration :

- `SQL_SOURCE` : dict de connexion à la base **Northwind** sur SQL Server.
  - `driver`: `{ODBC Driver 18 for SQL Server}`
  - `server`: instance SQL Server (ex: `DESKTOP-JLHVV0O\SQLEXPRESS`)
  - `database`: `Northwind`
  - `trusted_connection`: `yes`

- `DW_SERVER` : dict de connexion à la base **DWH** (destination).
  - mêmes clés, mais `database = DWH`

- `ACCESS_DB_PATH` : chemin vers `Northwind 2012.accdb`.

Le projet suppose donc :

- La base `Northwind` existe (si source SQL Server active).
- La base `DWH` sera créée par le script de création (ou existe déjà).
- Le fichier Access existe au chemin configuré.

#### 4.1.3 `create_sql_connection(config_dict=None, autocommit=False)`
Fonction pivot pour créer une connexion SQL Server via `pyodbc`.

**Étapes internes** :

1. Sélection de la config :
   - si `config_dict` fourni → copie de `config_dict`.
   - sinon → copie de `DatabaseConfig.DW_SERVER`.

2. Construction d’un tableau `parts` avec :
   - `DRIVER=...`
   - `SERVER=...`
   - `DATABASE=...`

3. Authentification :
   - si `trusted_connection` “yes/true/1” → ajoute `Trusted_Connection=yes`
   - sinon → exige `username` et `password`, ajoute `UID=...` et `PWD=...`

4. Sécurité (Driver 18) :
   - ajoute `Encrypt=yes` et `TrustServerCertificate=yes`

5. Concatène la chaîne de connexion, et retourne `pyodbc.connect(conn_str, autocommit=autocommit)`.

**Point important**: `autocommit=True` est utile pour les commandes DDL (ex: `CREATE DATABASE`) afin d’éviter certains blocages de transaction.

#### 4.1.4 `create_datawere_connection()`
Fonction de compatibilité (typo conservée) qui retourne `create_sql_connection(DatabaseConfig.DW_SERVER)`.

#### 4.1.5 `create_sqlalchemy_engine(config_dict)`
Crée un `sqlalchemy.create_engine(...)`, mais la chaîne est actuellement codée en dur vers un autre serveur/base (`DESKTOP-PT9IUSD\MYSERVERR/NEWW`).

- Dans la version actuelle du projet, la plupart des scripts utilisent `pyodbc` + `pandas.read_sql`.
- Cette fonction semble être un reliquat / exemple et n’est pas au cœur du pipeline principal.

---

### 4.2 Fonctions de connexion simplifiées — [connect.py](connect.py)

#### 4.2.1 Objectif du fichier
Ce fichier fournit une interface simple pour ouvrir des connexions SQL Server vers le DWH (ou une base alternative).

#### 4.2.2 `connect_sql_server(database: str | None = None)`
- Fait une copie de `DatabaseConfig.DW_SERVER`.
- Si `database` est fourni, remplace `cfg["database"]`.
- Retourne `create_sql_connection(cfg)`.

**Usage typique** :
- connexion sur `master` pour créer une base.
- connexion sur `DWH` pour exécuter du DDL ou du DML.

#### 4.2.3 `connect_data_werehouse()`
Alias de compatibilité (typo) qui renvoie une connexion sur la base DWH.

---

### 4.3 Tests de connectivité — [test_db_connection.py](test_db_connection.py)

#### 4.3.1 Objectif
Diagnostiquer rapidement :

- Version de `pyodbc`.
- Liste des drivers ODBC installés.
- Capacité à se connecter à l’instance SQL Server et à interroger la version.

#### 4.3.2 `show_environment()`
- Affiche `pyodbc.version`.
- Boucle sur `pyodbc.drivers()` pour lister les drivers.

Cela aide à vérifier la présence du driver SQL Server 18 et du driver Access.

#### 4.3.3 `try_connect(cfg, label)`
- Appelle `create_sql_connection(cfg)`.
- Exécute un `SELECT @@SERVERNAME, @@VERSION`.
- Affiche le nom du serveur et la version.

#### 4.3.4 `main()`
Teste deux connexions :

1. Connexion sur `master` (indépendante de l’existence de la base DWH).
2. Connexion sur la base `DatabaseConfig.DW_SERVER['database']` (par défaut `DWH`).

Ce script est la première étape recommandée avant la création du schéma ou l’ETL.

---

### 4.4 Création de la base et du schéma DWH — [create_database.py](create_database.py)

#### 4.4.1 Objectif
Automatiser :

1. La création de la base DWH si elle n’existe pas.
2. La création des tables dimensionnelles et de faits.
3. La création d’index pour accélérer les requêtes analytiques.

#### 4.4.2 `create_datawarehouse()`
**But** : créer la base `DWH` si absente.

**Mécanisme** :

- Construit une configuration `master_config` en copiant `DW_SERVER` et en fixant `database='master'`.
- Ouvre une connexion via `create_sql_connection(master_config, autocommit=True)`.
- Exécute un script SQL :
  - `IF NOT EXISTS (...) CREATE DATABASE [DWH]` sinon message “existe déjà”.

**Choix de conception** :
- `autocommit=True` est cohérent pour un `CREATE DATABASE`.
- Le script suppose que l’utilisateur Windows a le droit de créer une base.

#### 4.4.3 `create_dw_schema()`
**But** : créer les tables dans `DWH`.

- Ouvre une connexion via `connect_data_werehouse()`.

##### 4.4.3.1 Table `DimDate`
- Clé: `DateKey INT PRIMARY KEY`.
- Colonne `Date` unique.
- Attributs: `Year`, `Quarter`, `Month`, `Day`, `MonthName`, `DayOfWeek`, `IsWeekend`.

##### 4.4.3.2 Table `DimCustomer`
- Clé surrogate: `CustomerKey INT IDENTITY(1,1)`.
- Business key: `CustomerID` + `SourceSystem` (contrainte `UNIQUE`).
- Attributs: `CompanyName`, `ContactName`, `ContactTitle`, `Address`, `City`, `Region`, `PostalCode`, `Country`, `Phone`.

##### 4.4.3.3 Table `DimEmployee`
- Clé surrogate: `EmployeeKey INT IDENTITY(1,1)`.
- Business key: `EmployeeID` + `SourceSystem` (contrainte `UNIQUE`).
- Attributs: noms, titre, dates, adresse, etc.

##### 4.4.3.4 Table `FactOrders`
- Clé surrogate: `OrderKey INT IDENTITY(1,1)`.
- Colonnes principales: `OrderID`, `CustomerKey`, `EmployeeKey`, `OrderDateKey`, etc.
- Dates: stockées en double :
  - clés `OrderDateKey/RequiredDateKey/ShippedDateKey` (vers `DimDate`)
  - dates `OrderDate/RequiredDate/ShippedDate`.
- Mesures: `Freight`, `DeliveryDelayDays`, `TotalAmount`.
- Traçabilité: `SourceSystem`.

##### 4.4.3.5 Index
Le script ajoute :

- `IX_FactOrders_Dates` sur les clés de dates.
- `IX_FactOrders_Customer`, `IX_FactOrders_Employee`.
- `IX_FactOrders_IsDelivered`.

**Intérêt** :
- Accélérer les filtres par périodes, par client, par employé, et par statut de livraison.

#### 4.4.4 Exécution
Le bloc `if __name__ == "__main__":` enchaîne :

1. `create_datawarehouse()`
2. `create_dw_schema()`

Ce script est donc le “bootstrap” de la base analytique.

---

## 5) ETL — [etl_pipeline.py](etl_pipeline.py)

### 5.1 Objectif et philosophie
L’ETL vise à :

- Extraire depuis 2 systèmes (SQL Server + Access).
- Harmoniser les structures (noms de colonnes, formats, clés).
- Charger un schéma dimensionnel commun.

Le pipeline est “batch” :

- Il extrait toutes les tables nécessaires.
- Transforme des DataFrames.
- Charge les dimensions puis les faits.

### 5.2 Phase EXTRACT

#### 5.2.1 `extract_from_sql_server(table_name)`
- Connexion via `create_sql_connection(DatabaseConfig.SQL_SOURCE)`.
- Requête: `SELECT * FROM [table_name]`.
- Lecture via `pd.read_sql(query, conn)`.

**Remarque** : si la base SQL source est inaccessible, l’ETL bascule en mode “données vides” pour la source SQL.

#### 5.2.2 `extract_from_access(table_name)`
- Construit `conn_str` avec driver Access et `DBQ=...`.
- Connexion via `pyodbc.connect(conn_str)`.
- Lecture via `pd.read_sql`.

**Sensibilité** :
- Le driver Access doit être installé.
- Le chemin `.accdb` doit être correct.

#### 5.2.3 `extract_all_sources()`
Retourne un dictionnaire `data` contenant 8 DataFrames :

- `sql_customers`, `sql_employees`, `sql_orders`, `sql_order_details`
- `access_customers`, `access_employees`, `access_orders`, `access_order_details`

Chaque bloc (SQL et Access) est encapsulé dans un `try/except` ; en cas d’échec, le code retourne des DataFrames vides (et log un warning).

### 5.3 Phase TRANSFORM

#### 5.3.1 `transform_dim_date(orders_df)`
**But** : construire `DimDate` à partir des dates de commandes.

- Colonnes inspectées : `OrderDate`, `RequiredDate`, `ShippedDate`.
- Convertit en datetime (`pd.to_datetime(..., errors='coerce')`).
- Agrège toutes les dates uniques (type `date`).

**Fallback** :
- Si aucune date n’existe, génère une plage `1990-01-01` → `2030-12-31`.

**Sortie** : DataFrame avec `DateKey = YYYYMMDD` et attributs calendrier.

#### 5.3.2 `transform_dim_customer(sql_df, access_df)`
**But** : fusionner les clients SQL + Access.

- Ajoute `SourceSystem = 'SQL_Northwind'` pour SQL.
- Ajoute `SourceSystem = 'Access_Northwind'` pour Access.

**Harmonisation Access** :
- Map de colonnes (ex: `Company` → `CompanyName`, `Business Phone` → `Phone`, etc.).
- Supprime les colonnes dupliquées.
- Assure la présence des colonnes attendues (remplit `None` si manquantes).

**Sortie** : un DataFrame concaténé, `CustomerID` cast en string.

#### 5.3.3 `transform_dim_employee(sql_df, access_df)`
Similaire à `DimCustomer` :

- Concat des employés des deux sources.
- Map colonnes Access (`ID` → `EmployeeID`, etc.).
- Assure la présence des colonnes nécessaires.

#### 5.3.4 `normalize_access_columns(df)`
Fonction utilitaire dédiée à Access.

Problème résolu :
- Access peut avoir des colonnes avec espaces et libellés différents.

Solution :
- `col_map` convertit vers des noms attendus (ex: `Order ID` → `OrderID`).
- Si `ID` existe et `OrderID` manque, renomme `ID` en `OrderID`.
- Supprime les colonnes dupliquées.

#### 5.3.5 `transform_fact_orders(...)`
**But** : produire le fact `FactOrders` avec clés de dimensions.

Étapes :

1. Si `orders_df` vide → retourne DataFrame vide.
2. Copie le DF `orders_df`.
3. Si source Access → `normalize_access_columns`.
4. Ajoute `SourceSystem`.
5. Calcule `TotalAmount` par commande via `Order Details` :
   - `LineTotal = UnitPrice * Quantity`.
   - applique éventuellement `Discount`.
   - agrège par `OrderID`.
6. Convertit les dates en clés `YYYYMMDD` :
   - `OrderDateKey`, `RequiredDateKey`, `ShippedDateKey`.
7. Déduit :
   - `IsDelivered` = 1 si `ShippedDate` non null.
   - `DeliveryDelayDays` = `ShippedDate - RequiredDate`.

**Mapping vers surrogate keys** :

- Pour `CustomerKey` :
  - prend `dim_customer` filtré sur `SourceSystem`.
  - fait un `reset_index()` et transforme l’index en `CustomerKey` (+1).
  - merge sur `CustomerID`.

- Pour `EmployeeKey` :
  - même logique via `reset_index()` et (+1).
  - merge sur `EmployeeID`.

**Important (hypothèse forte)** :
- Cette technique suppose que l’ordre d’insertion dans `DimCustomer` / `DimEmployee` correspond exactement à l’index du DataFrame.
- Or les loaders de dimensions font un “DELETE + INSERT” dans l’ordre d’itération de `df.iterrows()` ; cela tend à respecter l’ordre du DataFrame, mais reste dépendant de l’ordre de concat et de la stabilité.

**Sortie** : DF avec colonnes finales attendues par `FactOrders`.

### 5.4 Phase LOAD

#### 5.4.1 `_clean_value(val)`
Convertit `NaN/NaT` en `None` (nécessaire pour `pyodbc`).

#### 5.4.2 `load_dim_date(df)`
- Pour chaque ligne, insert si la clé `DateKey` n’existe pas.
- Commit en fin.

#### 5.4.3 `load_dim_customer(df)`
- Efface `FactOrders` puis `DimCustomer` (contrainte FK).
- Reseed identity (`DBCC CHECKIDENT`).
- Insert toutes les lignes de `df`.

#### 5.4.4 `load_dim_employee(df)`
- Même stratégie que `DimCustomer`.

#### 5.4.5 `load_fact_orders(df)`
- Efface `FactOrders` et reseed.
- Pour chaque ligne :
  - skip si `CustomerKey` ou `EmployeeKey` ou `OrderDateKey` manquent.
  - insert sinon.

Le loader log `loaded` vs `skipped`.

### 5.5 Orchestration — `run_etl()`
La fonction imprime une bannière et orchestre :

1. EXTRACTION (`extract_all_sources`).
2. TRANSFORMATION :
   - normalise Access Orders pour la construction de `DimDate`.
   - génère `DimDate`, `DimCustomer`, `DimEmployee`.
   - construit `FactOrders` pour SQL et Access puis concat.
3. CHARGEMENT :
   - charge dimensions puis faits.
4. Affiche un résumé des volumes.

Le bloc `if __name__ == "__main__": run_etl()` permet l’exécution directe.

---

## 6) Dashboard HTML Plotly — [dashboard.py](dashboard.py)

### 6.1 But
Générer un fichier HTML (par défaut `dashboard.html`) contenant :

- KPIs (indicators).
- Graphiques (clients, employés, mois, CA, géographie, sources, etc.).
- Tableaux détaillés.

Ce mode est utile pour :

- Produire un livrable “statique” partageable.
- Ne pas dépendre d’un serveur web en continu.

### 6.2 Chargement des données — `load_dashboard_data()`

- Connexion à `DWH`.
- Requête SQL qui joint `FactOrders` aux dimensions (`DimCustomer`, `DimEmployee`, `DimDate`).
- Récupère :
  - attributs commande : dates, pays, ville, freight, total.
  - attributs client/employé.
  - attributs calendrier : Year, Month, MonthName, Quarter.
  - un champ `MonthYear = FORMAT(OrderDate, 'MM/yyyy')`.

Transformations post-SQL :

- cast `IsDelivered` en int.
- map vers `StatutLivraison`.
- nettoie `DeliveryDelayDays`.
- crée une `CategorieDelai` (à temps / léger retard / moyen / important).

### 6.3 Construction des visualisations
Le fichier définit une série de fonctions, chacune produisant une figure Plotly :

- `create_summary_kpis` : 8 indicateurs (2 lignes × 4 colonnes).
- `create_chart_by_customer` : barres empilées livrée/non livrée top 15.
- `create_chart_by_employee` : barres empilées par employé.
- `create_chart_by_month` : séries temporelles empilées.
- `create_revenue_by_month` : bar CA + courbe nombre de commandes (axes secondaires).
- `create_delivery_rate_by_customer` : taux par client (top 10) + ligne de référence.
- `create_source_comparison` : comparaison SQL vs Access sur 3 KPI.
- `create_geographic_analysis` : top 10 pays.
- `create_quarterly_analysis` : barres groupées par trimestre.

### 6.4 Tables

- `create_monthly_table` : agrégation par mois/année (commandes, livrées, CA, freight).
- `create_top_customers_table` : top 10 clients par CA.

### 6.5 Génération HTML — `generate_html_dashboard(df, output_file='dashboard.html')`

- Génère toutes les figures et tables.
- Compose une grande chaîne `html_content` incluant CSS et intégration Plotly (via CDN).
- Écrit le fichier.

### 6.6 Entrée principale — `main()`

- Charge les données.
- Affiche un résumé.
- Génère le fichier HTML.
- Ouvre automatiquement le navigateur.

---

## 7) Dashboard interactif Dash — [dashboard_app.py](dashboard_app.py)

### 7.1 But
Fournir un dashboard web interactif avec :

- Filtres (Année, Mois, Pays, Employé, Statut).
- Mise à jour via callbacks.
- Graphiques multiples + tableaux HTML.

Ce mode est utile pour :

- Exploration interactive.
- Présentation “live”.

### 7.2 Chargement des données — `load_data()`

- Connexion `DWH`.
- Requête join similaire au dashboard HTML.
- Calcule :
  - `StatutLivraison`.
  - `YearMonth` (concat `Year` + `Month` sur 2 digits).

Les données sont chargées au démarrage dans `df_global`.

### 7.3 Layout
Le layout décrit une page unique :

- Header (titre + résumé).
- Bloc filtres (5 dropdowns).
- KPIs (container mis à jour en callback).
- Multiples graphiques (employés, taux de livraison, mensuel, CA, trimestre, clients, geo, sources).
- Tableaux (mois/année et top clients).
- Footer.

### 7.4 Logique de filtrage — `filter_data(...)`
Applique successivement les filtres sur `df_global`.

### 7.5 Callbacks principaux
Plusieurs callbacks mettent à jour figures et tables, typiquement via :

1. `df = filter_data(...)`
2. agrégations `groupby`.
3. construction de figures Plotly.
4. retour à Dash.

Exemples :

- KPIs : total commandes, livrées, taux, CA, panier moyen, freight, clients.
- Top employés par CA.
- Taux livraison par client (avec ligne verticale moyenne).
- Évolution mensuelle.
- CA mensuel + nb commandes.
- Par employé (stacked bar).
- Par trimestre.
- Top clients.
- Geo (top pays).
- Sources (comparaison).
- Tableaux HTML formatés (avec styles).

### 7.6 Exécution
Le bloc `if __name__ == '__main__'` lance :

- un message de démarrage.
- `app.run(debug=True)`.

---

## 8) Parcours d’exécution recommandé (de bout en bout)

### Étape A — Vérifier les drivers et l’accès SQL
- Lancer [test_db_connection.py](test_db_connection.py).
- Vérifier que :
  - le driver SQL Server est présent.
  - la connexion à `master` fonctionne.

### Étape B — Créer la base DWH + tables
- Lancer [create_database.py](create_database.py).
- Vérifier que :
  - la base `DWH` existe.
  - les tables et index sont créés.

### Étape C — Exécuter l’ETL
- Lancer [etl_pipeline.py](etl_pipeline.py).
- Vérifier :
  - volumes chargés.
  - absence d’erreurs `pyodbc`.

### Étape D — Visualiser
Deux options :

- Dashboard HTML : lancer [dashboard.py](dashboard.py).
- Dashboard Dash : lancer [dashboard_app.py](dashboard_app.py) puis ouvrir `http://127.0.0.1:8050`.

---

## 9) Points d’attention techniques (risques, limites, cohérence)

### 9.1 Cohérence des surrogate keys
La méthode de mapping `reset_index()+1` dans l’ETL suppose que les dimensions seront chargées dans le même ordre que les DataFrames de dimensions.

- Si l’ordre change, les clés pourraient ne plus pointer vers les bonnes lignes.
- Dans un projet BI “production”, on mappe les surrogate keys en lisant réellement les dimensions en base (ou en faisant un MERGE et en récupérant les IDs).

### 9.2 Stratégie de chargement
`DimCustomer` et `DimEmployee` sont “truncate-like” (delete + reseed). C’est simple mais :

- casse l’historisation (pas de SCD Type 2).
- change les surrogate keys à chaque run (sauf si ordre strictement stable).

### 9.3 Index et performance
Les index créés sur `FactOrders` aident, mais :

- l’ETL fait beaucoup de `cursor.execute` ligne par ligne (peut être lent sur gros volumes).
- sur des volumes importants, préférer du `executemany` ou du bulk insert.

### 9.4 Access vs SQL Server
Les colonnes Access sont normalisées via mapping ; cependant :

- la qualité des champs dépend du fichier `.accdb`.
- certains champs peuvent manquer et sont remplis par `None`, ce qui peut réduire la richesse des analyses.

---

## 10) Annexes

### 10.1 Glossaire
- **DWH** : Data Warehouse.
- **ETL** : Extract, Transform, Load.
- **Dimension** : table descriptive (client, date, employé).
- **Fait** : table d’événements/transactions (commandes).
- **Surrogate key** : clé technique générée (IDENTITY).

### 10.2 Inventaire rapide des scripts
- [DatabaseConfig.py](DatabaseConfig.py) : config + factory de connexions.
- [connect.py](connect.py) : wrappers de connexion.
- [test_db_connection.py](test_db_connection.py) : diagnostic connectivité.
- [create_database.py](create_database.py) : création base + schéma.
- [etl_pipeline.py](etl_pipeline.py) : ETL complet.
- [dashboard.py](dashboard.py) : génération dashboard HTML Plotly.
- [dashboard_app.py](dashboard_app.py) : dashboard Dash interactif.

---

## 11) Conclusion

Le projet fournit un pipeline BI complet, compréhensible et démonstratif : multi-sources → DWH → ETL → reporting. Il est adapté à un contexte pédagogique / portfolio. Pour aller vers un contexte “production”, les priorités d’amélioration seraient :

- stabiliser le mapping des surrogate keys (lookup en base).
- optimiser les inserts (bulk).
- ajouter une gestion des incréments (chargement delta) et éventuellement SCD.
- ajouter une structuration en packages (si souhaité) et un `requirements.txt`.
