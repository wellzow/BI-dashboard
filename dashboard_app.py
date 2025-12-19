# dashboard_app.py
"""
Dashboard BI Interactif avec Dash
- Filtres par Année, Mois, Pays, Employé
- Mise à jour en temps réel
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dash import Dash, html, dcc, callback, Output, Input
from DatabaseConfig import create_sql_connection, DatabaseConfig


def load_data() -> pd.DataFrame:
    """Charge les données du DWH"""
    conn = create_sql_connection(DatabaseConfig.DW_SERVER)
    
    query = """
    SELECT 
        f.OrderID,
        f.OrderDate,
        f.IsDelivered,
        f.DeliveryDelayDays,
        f.Freight,
        f.ShipCountry,
        f.TotalAmount,
        f.SourceSystem,
        c.CompanyName AS CustomerName,
        c.Country AS CustomerCountry,
        e.FirstName + ' ' + e.LastName AS EmployeeName,
        d.Year,
        d.Month,
        d.MonthName,
        d.Quarter,
        FORMAT(f.OrderDate, 'MM/yyyy') AS MonthYear
    FROM FactOrders f
    JOIN DimCustomer c ON f.CustomerKey = c.CustomerKey
    JOIN DimEmployee e ON f.EmployeeKey = e.EmployeeKey
    JOIN DimDate d ON f.OrderDateKey = d.DateKey
    """
    
    df = pd.read_sql(query, conn)
    conn.close()
    
    df['IsDelivered'] = df['IsDelivered'].astype(int)
    df['StatutLivraison'] = df['IsDelivered'].map({1: 'Livrée', 0: 'Non livrée'})
    df['YearMonth'] = df['Year'].astype(str) + df['Month'].astype(str).str.zfill(2)
    
    return df


# Charger les données au démarrage
print("📊 Chargement des données...")
df_global = load_data()
print(f"   ✓ {len(df_global)} commandes chargées")

# Créer l'app Dash
app = Dash(__name__)
app.title = "Dashboard BI - Analyse des Livraisons"

# Layout
app.layout = html.Div([
    # Header
    html.Div([
        html.H1("📊 Dashboard BI - Analyse des Livraisons", 
                style={'margin': '0', 'fontSize': '2.2em', 'textShadow': '2px 2px 4px rgba(0,0,0,0.2)'}),
        html.P("Commandes livrées et non livrées par Client, Employé et Période (MM/AAAA)",
               style={'margin': '8px 0 0 0', 'opacity': '0.9', 'fontSize': '1.1em'}),
        html.P(f"🕐 Données: {len(df_global)} commandes | Rafraîchissement en temps réel",
               style={'margin': '8px 0 0 0', 'opacity': '0.8'})
    ], style={
        'background': 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
        'color': 'white',
        'padding': '25px',
        'borderRadius': '15px',
        'marginBottom': '25px',
        'textAlign': 'center',
        'boxShadow': '0 10px 30px rgba(102, 126, 234, 0.3)'
    }),
    
    # Filtres
    html.Div([
        html.Div([
            html.Label("📅 Année", style={'fontWeight': 'bold', 'marginBottom': '5px', 'display': 'block'}),
            dcc.Dropdown(
                id='filter-year',
                options=[{'label': 'Toutes', 'value': 'all'}] + 
                        [{'label': str(y), 'value': y} for y in sorted(df_global['Year'].unique())],
                value='all',
                clearable=False,
                style={'width': '100%'}
            )
        ], style={'flex': '1', 'minWidth': '150px'}),
        
        html.Div([
            html.Label("📆 Mois", style={'fontWeight': 'bold', 'marginBottom': '5px', 'display': 'block'}),
            dcc.Dropdown(
                id='filter-month',
                options=[{'label': 'Tous', 'value': 'all'}] + 
                        [{'label': f"{m:02d}", 'value': m} for m in range(1, 13)],
                value='all',
                clearable=False,
                style={'width': '100%'}
            )
        ], style={'flex': '1', 'minWidth': '150px'}),
        
        html.Div([
            html.Label("🌍 Pays", style={'fontWeight': 'bold', 'marginBottom': '5px', 'display': 'block'}),
            dcc.Dropdown(
                id='filter-country',
                options=[{'label': 'Tous', 'value': 'all'}] + 
                        [{'label': c, 'value': c} for c in sorted(df_global['ShipCountry'].unique())],
                value='all',
                clearable=False,
                style={'width': '100%'}
            )
        ], style={'flex': '1', 'minWidth': '150px'}),
        
        html.Div([
            html.Label("👤 Employé", style={'fontWeight': 'bold', 'marginBottom': '5px', 'display': 'block'}),
            dcc.Dropdown(
                id='filter-employee',
                options=[{'label': 'Tous', 'value': 'all'}] + 
                        [{'label': e, 'value': e} for e in sorted(df_global['EmployeeName'].unique())],
                value='all',
                clearable=False,
                style={'width': '100%'}
            )
        ], style={'flex': '1', 'minWidth': '200px'}),
        
        html.Div([
            html.Label("📦 Statut", style={'fontWeight': 'bold', 'marginBottom': '5px', 'display': 'block'}),
            dcc.Dropdown(
                id='filter-status',
                options=[
                    {'label': 'Tous', 'value': 'all'},
                    {'label': '✅ Livrée', 'value': 'Livrée'},
                    {'label': '⏳ Non livrée', 'value': 'Non livrée'}
                ],
                value='all',
                clearable=False,
                style={'width': '100%'}
            )
        ], style={'flex': '1', 'minWidth': '150px'}),
    ], style={
        'display': 'flex',
        'gap': '20px',
        'flexWrap': 'wrap',
        'background': 'white',
        'padding': '20px',
        'borderRadius': '15px',
        'boxShadow': '0 5px 20px rgba(0,0,0,0.1)',
        'marginBottom': '25px'
    }),
    
    # KPIs
    html.Div(id='kpis-container', style={'marginBottom': '25px'}),
    
    # Graphiques Row 1
    html.Div([
        html.Div([dcc.Graph(id='graph-top-employees')], 
                 style={'flex': '1', 'background': 'white', 'borderRadius': '15px', 
                        'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px'}),
        html.Div([dcc.Graph(id='graph-delivery-rate')], 
                 style={'flex': '1', 'background': 'white', 'borderRadius': '15px',
                        'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px'})
    ], style={'display': 'flex', 'gap': '20px', 'marginBottom': '25px'}),
    
    # Evolution mensuelle
    html.Div([dcc.Graph(id='graph-monthly')], 
             style={'background': 'white', 'borderRadius': '15px',
                    'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px', 'marginBottom': '25px'}),
    
    # CA mensuel
    html.Div([dcc.Graph(id='graph-revenue')], 
             style={'background': 'white', 'borderRadius': '15px',
                    'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px', 'marginBottom': '25px'}),
    
    # Graphiques Row 2
    html.Div([
        html.Div([dcc.Graph(id='graph-employee')], 
                 style={'flex': '1', 'background': 'white', 'borderRadius': '15px',
                        'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px'}),
        html.Div([dcc.Graph(id='graph-quarterly')], 
                 style={'flex': '1', 'background': 'white', 'borderRadius': '15px',
                        'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px'})
    ], style={'display': 'flex', 'gap': '20px', 'marginBottom': '25px'}),
    
    # Top clients
    html.Div([dcc.Graph(id='graph-customer')], 
             style={'background': 'white', 'borderRadius': '15px',
                    'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px', 'marginBottom': '25px'}),
    
    # Géographie et Sources
    html.Div([
        html.Div([dcc.Graph(id='graph-geo')], 
                 style={'flex': '1', 'background': 'white', 'borderRadius': '15px',
                        'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px'}),
        html.Div([dcc.Graph(id='graph-source')], 
                 style={'flex': '1', 'background': 'white', 'borderRadius': '15px',
                        'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '15px'})
    ], style={'display': 'flex', 'gap': '20px', 'marginBottom': '25px'}),
    
    # Section Tableaux
    html.Div([
        html.H2("📋 Tableaux Détaillés", style={'color': 'white', 'margin': '0'})
    ], style={
        'background': 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
        'padding': '15px 25px',
        'borderRadius': '10px',
        'marginBottom': '20px',
        'boxShadow': '0 5px 15px rgba(102, 126, 234, 0.3)'
    }),
    
    # Tableaux Row
    html.Div([
        html.Div([
            html.H3("📅 Détail par Mois/Année", style={'color': '#667eea', 'marginTop': '0'}),
            html.Div(id='table-monthly')
        ], style={'flex': '1', 'background': 'white', 'borderRadius': '15px',
                  'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '20px'}),
        html.Div([
            html.H3("🏆 Top 10 Clients par CA", style={'color': '#667eea', 'marginTop': '0'}),
            html.Div(id='table-customers')
        ], style={'flex': '1', 'background': 'white', 'borderRadius': '15px',
                  'boxShadow': '0 5px 20px rgba(0,0,0,0.1)', 'padding': '20px'})
    ], style={'display': 'flex', 'gap': '20px', 'marginBottom': '25px'}),
    
    # Footer
    html.Div([
        html.P("📈 Dashboard généré depuis le Data Warehouse DWH"),
        html.P(f"🔗 Sources: SQL Server Northwind + Access Northwind"),
        html.P("💡 Utilisez les filtres ci-dessus pour affiner l'analyse")
    ], style={'textAlign': 'center', 'padding': '20px', 'color': '#666'})
    
], style={
    'fontFamily': "'Segoe UI', Tahoma, Geneva, Verdana, sans-serif",
    'padding': '20px',
    'background': 'linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%)',
    'minHeight': '100vh'
})


def filter_data(year, month, country, employee, status):
    """Applique les filtres aux données"""
    df = df_global.copy()
    
    if year != 'all':
        df = df[df['Year'] == year]
    if month != 'all':
        df = df[df['Month'] == month]
    if country != 'all':
        df = df[df['ShipCountry'] == country]
    if employee != 'all':
        df = df[df['EmployeeName'] == employee]
    if status != 'all':
        df = df[df['StatutLivraison'] == status]
    
    return df


@callback(
    Output('kpis-container', 'children'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_kpis(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    total = len(df)
    delivered = df['IsDelivered'].sum()
    not_delivered = total - delivered
    rate = (delivered / total * 100) if total > 0 else 0
    revenue = df['TotalAmount'].sum()
    avg_order = df['TotalAmount'].mean() if total > 0 else 0
    freight = df['Freight'].sum()
    clients = df['CustomerName'].nunique()
    
    kpi_style = {
        'textAlign': 'center',
        'padding': '20px',
        'background': 'white',
        'borderRadius': '15px',
        'boxShadow': '0 5px 20px rgba(0,0,0,0.1)',
        'flex': '1',
        'minWidth': '150px'
    }
    
    return html.Div([
        html.Div([
            html.Div("📦 Total Commandes", style={'fontSize': '14px', 'color': '#666', 'fontWeight': 'bold'}),
            html.Div(f"{total:,}", style={'fontSize': '42px', 'fontWeight': 'bold', 'color': '#667eea'})
        ], style=kpi_style),
        html.Div([
            html.Div("✅ Livrées", style={'fontSize': '14px', 'color': '#666', 'fontWeight': 'bold'}),
            html.Div(f"{delivered:,}", style={'fontSize': '42px', 'fontWeight': 'bold', 'color': '#2ecc71'})
        ], style=kpi_style),
        html.Div([
            html.Div("⏳ Non livrées", style={'fontSize': '14px', 'color': '#666', 'fontWeight': 'bold'}),
            html.Div(f"{not_delivered:,}", style={'fontSize': '42px', 'fontWeight': 'bold', 'color': '#e74c3c'})
        ], style=kpi_style),
        html.Div([
            html.Div("🎯 Taux Livraison", style={'fontSize': '14px', 'color': '#666', 'fontWeight': 'bold'}),
            html.Div(f"{rate:.1f}%", style={'fontSize': '42px', 'fontWeight': 'bold', 'color': '#2ecc71'})
        ], style=kpi_style),
        html.Div([
            html.Div("💰 CA Total", style={'fontSize': '14px', 'color': '#666', 'fontWeight': 'bold'}),
            html.Div(f"${revenue:,.0f}", style={'fontSize': '36px', 'fontWeight': 'bold', 'color': '#27ae60'})
        ], style=kpi_style),
        html.Div([
            html.Div("🛒 Panier Moyen", style={'fontSize': '14px', 'color': '#666', 'fontWeight': 'bold'}),
            html.Div(f"${avg_order:,.0f}", style={'fontSize': '36px', 'fontWeight': 'bold', 'color': '#3498db'})
        ], style=kpi_style),
        html.Div([
            html.Div("🚚 Frais Transport", style={'fontSize': '14px', 'color': '#666', 'fontWeight': 'bold'}),
            html.Div(f"${freight:,.0f}", style={'fontSize': '36px', 'fontWeight': 'bold', 'color': '#9b59b6'})
        ], style=kpi_style),
        html.Div([
            html.Div("👥 Clients", style={'fontSize': '14px', 'color': '#666', 'fontWeight': 'bold'}),
            html.Div(f"{clients}", style={'fontSize': '42px', 'fontWeight': 'bold', 'color': '#e74c3c'})
        ], style=kpi_style),
    ], style={'display': 'flex', 'gap': '15px', 'flexWrap': 'wrap'})


@callback(
    Output('graph-top-employees', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_top_employees(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    emp_revenue = df.groupby('EmployeeName')['TotalAmount'].sum().reset_index()
    emp_revenue = emp_revenue.sort_values('TotalAmount', ascending=True).tail(5)
    
    fig = go.Figure(go.Bar(
        y=emp_revenue['EmployeeName'],
        x=emp_revenue['TotalAmount'],
        orientation='h',
        marker_color='#667eea',
        text=emp_revenue['TotalAmount'].apply(lambda x: f"${x:,.0f}"),
        textposition='outside'
    ))
    
    fig.update_layout(
        title={"text": "🏆 Top 5 Employés par CA", "font": {"size": 16}},
        xaxis_title="CA ($)",
        height=350,
        margin=dict(l=120, r=80, t=50, b=40)
    )
    
    return fig


@callback(
    Output('graph-delivery-rate', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_delivery_rate(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    customer_stats = df.groupby('CustomerName').agg({
        'OrderID': 'count',
        'IsDelivered': 'sum'
    }).reset_index()
    customer_stats['TauxLivraison'] = (customer_stats['IsDelivered'] / customer_stats['OrderID'] * 100).round(1)
    customer_stats = customer_stats[customer_stats['OrderID'] >= 3]
    customer_stats = customer_stats.sort_values('TauxLivraison', ascending=True).tail(10)
    
    colors = ['#e74c3c' if x < 80 else '#f39c12' if x < 95 else '#2ecc71' for x in customer_stats['TauxLivraison']]
    
    fig = go.Figure(go.Bar(
        y=customer_stats['CustomerName'],
        x=customer_stats['TauxLivraison'],
        orientation='h',
        marker_color=colors,
        text=customer_stats['TauxLivraison'].apply(lambda x: f"{x:.0f}%"),
        textposition='outside'
    ))
    
    avg_rate = df['IsDelivered'].mean() * 100
    fig.add_vline(x=avg_rate, line_dash="dash", line_color="#667eea",
                  annotation_text=f"Moy. {avg_rate:.1f}%", annotation_position="top")
    
    fig.update_layout(
        title={"text": "📈 Taux de Livraison par Client (Top 10)", "font": {"size": 16}},
        xaxis_title="Taux (%)",
        xaxis=dict(range=[0, 105]),
        height=350,
        margin=dict(l=150, r=60, t=50, b=40)
    )
    
    return fig


@callback(
    Output('graph-monthly', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_monthly(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    monthly = df.groupby(['YearMonth', 'MonthYear', 'StatutLivraison']).size().reset_index(name='NbCommandes')
    monthly = monthly.sort_values('YearMonth')
    
    fig = go.Figure()
    colors = {'Livrée': '#2ecc71', 'Non livrée': '#f39c12'}
    
    for statut in ['Livrée', 'Non livrée']:
        data = monthly[monthly['StatutLivraison'] == statut]
        if not data.empty:
            fig.add_trace(go.Scatter(
                name=f"{'✅' if statut == 'Livrée' else '⏳'} {statut}",
                x=data['MonthYear'],
                y=data['NbCommandes'],
                mode='lines+markers',
                fill='tonexty' if statut == 'Non livrée' else 'tozeroy',
                line=dict(color=colors[statut], width=2),
                marker=dict(size=8)
            ))
    
    fig.update_layout(
        title={"text": "📅 Évolution des Commandes par Mois (MM/AAAA)", "font": {"size": 16}},
        xaxis_title="Mois/Année",
        yaxis_title="Nombre de commandes",
        height=350,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        xaxis=dict(tickangle=45),
        hovermode='x unified'
    )
    
    return fig


@callback(
    Output('graph-revenue', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_revenue(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    monthly_revenue = df.groupby(['YearMonth', 'MonthYear']).agg({
        'TotalAmount': 'sum',
        'OrderID': 'count'
    }).reset_index()
    monthly_revenue = monthly_revenue.sort_values('YearMonth')
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    fig.add_trace(go.Bar(
        name='💰 CA',
        x=monthly_revenue['MonthYear'],
        y=monthly_revenue['TotalAmount'],
        marker_color='#3498db',
        opacity=0.7
    ), secondary_y=False)
    
    fig.add_trace(go.Scatter(
        name='📦 Nb Commandes',
        x=monthly_revenue['MonthYear'],
        y=monthly_revenue['OrderID'],
        mode='lines+markers',
        line=dict(color='#e74c3c', width=3),
        marker=dict(size=8)
    ), secondary_y=True)
    
    fig.update_layout(
        title={"text": "💵 Chiffre d'Affaires et Volume par Mois", "font": {"size": 16}},
        height=350,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        xaxis=dict(tickangle=45),
        hovermode='x unified'
    )
    
    fig.update_yaxes(title_text="CA ($)", secondary_y=False)
    fig.update_yaxes(title_text="Nb Commandes", secondary_y=True)
    
    return fig


@callback(
    Output('graph-employee', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_employee(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    employee_stats = df.groupby(['EmployeeName', 'StatutLivraison']).size().reset_index(name='NbCommandes')
    pivot = employee_stats.pivot(index='EmployeeName', columns='StatutLivraison', values='NbCommandes').fillna(0)
    pivot['Total'] = pivot.sum(axis=1)
    pivot = pivot.sort_values('Total', ascending=True)
    
    fig = go.Figure()
    
    if 'Livrée' in pivot.columns:
        fig.add_trace(go.Bar(
            name='✅ Livrée',
            y=pivot.index,
            x=pivot['Livrée'],
            orientation='h',
            marker_color='#2ecc71',
            text=pivot['Livrée'].astype(int),
            textposition='inside'
        ))
    
    if 'Non livrée' in pivot.columns:
        fig.add_trace(go.Bar(
            name='⏳ Non livrée',
            y=pivot.index,
            x=pivot['Non livrée'],
            orientation='h',
            marker_color='#f39c12',
            text=pivot['Non livrée'].astype(int),
            textposition='inside'
        ))
    
    fig.update_layout(
        title={"text": "👤 Commandes par Employé", "font": {"size": 16}},
        barmode='stack',
        xaxis_title="Nombre de commandes",
        height=400,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        margin=dict(l=150)
    )
    
    return fig


@callback(
    Output('graph-quarterly', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_quarterly(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    quarterly = df.groupby(['Year', 'Quarter', 'StatutLivraison']).size().reset_index(name='NbCommandes')
    quarterly['Trimestre'] = 'Q' + quarterly['Quarter'].astype(str) + ' ' + quarterly['Year'].astype(str)
    
    fig = px.bar(
        quarterly,
        x='Trimestre',
        y='NbCommandes',
        color='StatutLivraison',
        color_discrete_map={'Livrée': '#2ecc71', 'Non livrée': '#f39c12'},
        barmode='group',
        text='NbCommandes'
    )
    
    fig.update_layout(
        title={"text": "📊 Commandes par Trimestre", "font": {"size": 16}},
        xaxis_title="Trimestre",
        yaxis_title="Nombre de commandes",
        height=400,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5)
    )
    fig.update_traces(textposition='outside')
    
    return fig


@callback(
    Output('graph-customer', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_customer(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    customer_stats = df.groupby(['CustomerName', 'StatutLivraison']).size().reset_index(name='NbCommandes')
    pivot = customer_stats.pivot(index='CustomerName', columns='StatutLivraison', values='NbCommandes').fillna(0)
    pivot['Total'] = pivot.sum(axis=1)
    pivot = pivot.sort_values('Total', ascending=True).tail(15)
    
    fig = go.Figure()
    
    if 'Livrée' in pivot.columns:
        fig.add_trace(go.Bar(
            name='✅ Livrée',
            y=pivot.index,
            x=pivot['Livrée'],
            orientation='h',
            marker_color='#2ecc71',
            text=pivot['Livrée'].astype(int),
            textposition='inside'
        ))
    
    if 'Non livrée' in pivot.columns:
        fig.add_trace(go.Bar(
            name='⏳ Non livrée',
            y=pivot.index,
            x=pivot['Non livrée'],
            orientation='h',
            marker_color='#f39c12',
            text=pivot['Non livrée'].astype(int),
            textposition='inside'
        ))
    
    fig.update_layout(
        title={"text": "📦 Top 15 Clients par Commandes", "font": {"size": 16}},
        barmode='stack',
        xaxis_title="Nombre de commandes",
        height=500,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        margin=dict(l=180)
    )
    
    return fig


@callback(
    Output('graph-geo', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_geo(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    country_stats = df.groupby('ShipCountry').agg({
        'OrderID': 'count',
        'TotalAmount': 'sum',
        'IsDelivered': 'mean'
    }).reset_index()
    country_stats.columns = ['Pays', 'Commandes', 'CA', 'TauxLivraison']
    country_stats = country_stats.sort_values('Commandes', ascending=True).tail(10)
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        y=country_stats['Pays'],
        x=country_stats['Commandes'],
        orientation='h',
        marker_color='#667eea',
        text=country_stats['Commandes'],
        textposition='outside'
    ))
    
    fig.update_layout(
        title={"text": "🌍 Top 10 Pays par Commandes", "font": {"size": 16}},
        xaxis_title="Nombre de commandes",
        height=400,
        margin=dict(l=120)
    )
    
    return fig


@callback(
    Output('graph-source', 'figure'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_source(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    source_stats = df.groupby('SourceSystem').agg({
        'OrderID': 'count',
        'TotalAmount': 'sum',
        'IsDelivered': 'mean'
    }).reset_index()
    source_stats.columns = ['Source', 'Commandes', 'CA', 'TauxLivraison']
    source_stats['TauxLivraison'] = source_stats['TauxLivraison'] * 100
    
    fig = make_subplots(rows=1, cols=3, subplot_titles=('Nb Commandes', 'CA Total ($)', 'Taux Livraison (%)'))
    colors = ['#667eea', '#764ba2']
    
    fig.add_trace(go.Bar(
        x=source_stats['Source'],
        y=source_stats['Commandes'],
        marker_color=colors[:len(source_stats)],
        text=source_stats['Commandes'],
        textposition='outside',
        showlegend=False
    ), row=1, col=1)
    
    fig.add_trace(go.Bar(
        x=source_stats['Source'],
        y=source_stats['CA'],
        marker_color=colors[:len(source_stats)],
        text=source_stats['CA'].apply(lambda x: f"${x:,.0f}"),
        textposition='outside',
        showlegend=False
    ), row=1, col=2)
    
    fig.add_trace(go.Bar(
        x=source_stats['Source'],
        y=source_stats['TauxLivraison'],
        marker_color=colors[:len(source_stats)],
        text=source_stats['TauxLivraison'].apply(lambda x: f"{x:.1f}%"),
        textposition='outside',
        showlegend=False
    ), row=1, col=3)
    
    fig.update_layout(
        title={"text": "🔄 Comparaison SQL Server vs Access", "font": {"size": 16}},
        height=350
    )
    
    return fig


@callback(
    Output('table-monthly', 'children'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_table_monthly(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    monthly = df.groupby(['YearMonth', 'MonthYear']).agg({
        'OrderID': 'count',
        'IsDelivered': 'sum',
        'TotalAmount': 'sum',
        'Freight': 'sum'
    }).reset_index()
    
    monthly.columns = ['YearMonth', 'Mois/Année', 'Total', 'Livrées', 'CA ($)', 'Frais ($)']
    monthly['Non Livrées'] = monthly['Total'] - monthly['Livrées']
    monthly['Taux (%)'] = (monthly['Livrées'] / monthly['Total'] * 100).round(1)
    monthly = monthly.sort_values('YearMonth').tail(12)
    
    # Créer le tableau HTML
    table_header = [
        html.Thead(html.Tr([
            html.Th(col, style={'background': 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)', 
                                'color': 'white', 'padding': '12px', 'textAlign': 'left'})
            for col in ['Mois/Année', 'Total', 'Livrées', 'Non Livrées', 'Taux (%)', 'CA ($)']
        ]))
    ]
    
    table_body = [html.Tbody([
        html.Tr([
            html.Td(row['Mois/Année'], style={'padding': '10px', 'borderBottom': '1px solid #eee'}),
            html.Td(row['Total'], style={'padding': '10px', 'borderBottom': '1px solid #eee'}),
            html.Td(row['Livrées'], style={'padding': '10px', 'borderBottom': '1px solid #eee', 'color': '#2ecc71', 'fontWeight': 'bold'}),
            html.Td(row['Non Livrées'], style={'padding': '10px', 'borderBottom': '1px solid #eee', 'color': '#e74c3c', 'fontWeight': 'bold'}),
            html.Td(f"{row['Taux (%)']}%", style={'padding': '10px', 'borderBottom': '1px solid #eee'}),
            html.Td(f"${row['CA ($)']:,.0f}", style={'padding': '10px', 'borderBottom': '1px solid #eee'})
        ], style={'background': '#f8f9ff' if i % 2 == 0 else 'white'})
        for i, (_, row) in enumerate(monthly.iterrows())
    ])]
    
    return html.Table(table_header + table_body, style={'width': '100%', 'borderCollapse': 'collapse', 'fontSize': '0.9em'})


@callback(
    Output('table-customers', 'children'),
    Input('filter-year', 'value'),
    Input('filter-month', 'value'),
    Input('filter-country', 'value'),
    Input('filter-employee', 'value'),
    Input('filter-status', 'value')
)
def update_table_customers(year, month, country, employee, status):
    df = filter_data(year, month, country, employee, status)
    
    top_customers = df.groupby('CustomerName').agg({
        'OrderID': 'count',
        'TotalAmount': 'sum',
        'IsDelivered': 'mean'
    }).reset_index()
    
    top_customers.columns = ['Client', 'Nb Cmd', 'CA ($)', 'Taux (%)']
    top_customers['Taux (%)'] = (top_customers['Taux (%)'] * 100).round(1)
    top_customers = top_customers.sort_values('CA ($)', ascending=False).head(10)
    
    # Créer le tableau HTML
    table_header = [
        html.Thead(html.Tr([
            html.Th(col, style={'background': 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)', 
                                'color': 'white', 'padding': '12px', 'textAlign': 'left'})
            for col in ['Client', 'Nb Cmd', 'CA ($)', 'Taux (%)']
        ]))
    ]
    
    table_body = [html.Tbody([
        html.Tr([
            html.Td(row['Client'][:25] + '...' if len(row['Client']) > 25 else row['Client'], 
                    style={'padding': '10px', 'borderBottom': '1px solid #eee'}),
            html.Td(row['Nb Cmd'], style={'padding': '10px', 'borderBottom': '1px solid #eee'}),
            html.Td(f"${row['CA ($)']:,.0f}", style={'padding': '10px', 'borderBottom': '1px solid #eee', 'color': '#27ae60', 'fontWeight': 'bold'}),
            html.Td(f"{row['Taux (%)']}%", style={'padding': '10px', 'borderBottom': '1px solid #eee',
                    'color': '#2ecc71' if row['Taux (%)'] >= 95 else '#f39c12' if row['Taux (%)'] >= 80 else '#e74c3c'})
        ], style={'background': '#f8f9ff' if i % 2 == 0 else 'white'})
        for i, (_, row) in enumerate(top_customers.iterrows())
    ])]
    
    return html.Table(table_header + table_body, style={'width': '100%', 'borderCollapse': 'collapse', 'fontSize': '0.9em'})


if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("🚀 Démarrage du Dashboard Interactif")
    print("=" * 60)
    print("\n👉 Ouvrez votre navigateur: http://127.0.0.1:8050")
    print("   Ctrl+C pour arrêter le serveur\n")
    app.run(debug=True)
