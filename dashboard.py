# dashboard.py
"""
Dashboard BI Amélioré: Analyse complète des commandes
- KPIs avancés (CA, Panier Moyen, Taux)
- Analyses par Client, Employé, Période
- Performance de livraison (délais)
- Analyse géographique

"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from DatabaseConfig import create_sql_connection, DatabaseConfig


def load_dashboard_data() -> pd.DataFrame:
    """Charge les données du DWH pour le dashboard"""
    print("📊 Chargement des données du dashboard...")
    
    conn = create_sql_connection(DatabaseConfig.DW_SERVER)
    
    query = """
    SELECT 
        f.OrderID,
        f.OrderDate,
        f.ShippedDate,
        f.RequiredDate,
        f.IsDelivered,
        f.DeliveryDelayDays,
        f.Freight,
        f.ShipCountry,
        f.ShipCity,
        c.CustomerKey,
        c.CompanyName AS CustomerName,
        c.City AS CustomerCity,
        c.Country AS CustomerCountry,
        e.EmployeeKey,
        e.FirstName + ' ' + e.LastName AS EmployeeName,
        d.Year,
        d.Month,
        d.MonthName,
        d.Quarter,
        FORMAT(f.OrderDate, 'MM/yyyy') AS MonthYear,
        f.TotalAmount,
        f.SourceSystem
    FROM FactOrders f
    JOIN DimCustomer c ON f.CustomerKey = c.CustomerKey
    JOIN DimEmployee e ON f.EmployeeKey = e.EmployeeKey
    JOIN DimDate d ON f.OrderDateKey = d.DateKey
    """
    
    df = pd.read_sql(query, conn)
    conn.close()
    
    # Convertir IsDelivered booléen en int puis en libellé
    df['IsDelivered'] = df['IsDelivered'].astype(int)
    df['StatutLivraison'] = df['IsDelivered'].map({1: 'Livrée', 0: 'Non livrée'})
    
    # Nettoyer DeliveryDelayDays
    df['DeliveryDelayDays'] = pd.to_numeric(df['DeliveryDelayDays'], errors='coerce').fillna(0)
    
    # Catégoriser les délais de livraison
    def categorize_delay(days):
        if pd.isna(days) or days <= 0:
            return 'À temps ou en avance'
        elif days <= 3:
            return 'Léger retard (1-3j)'
        elif days <= 7:
            return 'Retard moyen (4-7j)'
        else:
            return 'Retard important (>7j)'
    
    df['CategorieDelai'] = df['DeliveryDelayDays'].apply(categorize_delay)
    
    print(f"   ✓ {len(df)} commandes chargées")
    return df


def create_summary_kpis(df: pd.DataFrame) -> go.Figure:
    """Crée les KPIs de synthèse améliorés"""
    total_orders = len(df)
    delivered = df['IsDelivered'].sum()
    not_delivered = total_orders - delivered
    delivery_rate = (delivered / total_orders * 100) if total_orders > 0 else 0
    total_revenue = df['TotalAmount'].sum()
    avg_order = df['TotalAmount'].mean()
    total_freight = df['Freight'].sum()
    
    fig = make_subplots(
        rows=2, cols=4,
        specs=[[{"type": "indicator"}, {"type": "indicator"}, {"type": "indicator"}, {"type": "indicator"}],
               [{"type": "indicator"}, {"type": "indicator"}, {"type": "indicator"}, {"type": "indicator"}]],
        vertical_spacing=0.25,
        horizontal_spacing=0.08
    )
    
    # Ligne 1: Commandes
    fig.add_trace(go.Indicator(
        mode="number",
        value=total_orders,
        title={"text": "<b>📦 Total Commandes</b>", "font": {"size": 16, "color": "#333"}},
        number={"font": {"size": 48, "color": "#667eea", "family": "Arial Black"}}
    ), row=1, col=1)
    
    fig.add_trace(go.Indicator(
        mode="number+delta",
        value=delivered,
        title={"text": "<b>✅ Livrées</b>", "font": {"size": 16, "color": "#333"}},
        number={"font": {"size": 48, "color": "#2ecc71", "family": "Arial Black"}},
        delta={"reference": total_orders, "relative": True, "valueformat": ".1%", "position": "bottom"}
    ), row=1, col=2)
    
    fig.add_trace(go.Indicator(
        mode="number",
        value=not_delivered,
        title={"text": "<b>⏳ Non livrées</b>", "font": {"size": 16, "color": "#333"}},
        number={"font": {"size": 48, "color": "#e74c3c", "family": "Arial Black"}}
    ), row=1, col=3)
    
    fig.add_trace(go.Indicator(
        mode="gauge+number",
        value=delivery_rate,
        title={"text": "<b>🎯 Taux Livraison</b>", "font": {"size": 16, "color": "#333"}},
        number={"suffix": "%", "font": {"size": 32, "color": "#2ecc71", "family": "Arial Black"}},
        gauge={
            'axis': {'range': [0, 100], 'tickwidth': 2, 'tickcolor': "#333"},
            'bar': {'color': "#2ecc71", 'thickness': 0.75},
            'bgcolor': "white",
            'borderwidth': 2,
            'bordercolor': "#ddd",
            'steps': [
                {'range': [0, 50], 'color': "#ffcccc"},
                {'range': [50, 80], 'color': "#ffffcc"},
                {'range': [80, 100], 'color': "#ccffcc"}
            ],
            'threshold': {
                'line': {'color': "#2ecc71", 'width': 4},
                'thickness': 0.8,
                'value': delivery_rate
            }
        }
    ), row=1, col=4)
    
    # Ligne 2: CA et métriques
    fig.add_trace(go.Indicator(
        mode="number",
        value=total_revenue,
        title={"text": "<b>💰 CA Total</b>", "font": {"size": 16, "color": "#333"}},
        number={"prefix": "$", "font": {"size": 42, "color": "#27ae60", "family": "Arial Black"}, "valueformat": ",.0f"}
    ), row=2, col=1)
    
    fig.add_trace(go.Indicator(
        mode="number",
        value=avg_order,
        title={"text": "<b>🛒 Panier Moyen</b>", "font": {"size": 16, "color": "#333"}},
        number={"prefix": "$", "font": {"size": 42, "color": "#3498db", "family": "Arial Black"}, "valueformat": ",.0f"}
    ), row=2, col=2)
    
    fig.add_trace(go.Indicator(
        mode="number",
        value=total_freight,
        title={"text": "<b>🚚 Frais Transport</b>", "font": {"size": 16, "color": "#333"}},
        number={"prefix": "$", "font": {"size": 42, "color": "#9b59b6", "family": "Arial Black"}, "valueformat": ",.0f"}
    ), row=2, col=3)
    
    fig.add_trace(go.Indicator(
        mode="number",
        value=df['CustomerName'].nunique(),
        title={"text": "<b>👥 Clients Actifs</b>", "font": {"size": 16, "color": "#333"}},
        number={"font": {"size": 48, "color": "#e74c3c", "family": "Arial Black"}}
    ), row=2, col=4)
    
    fig.update_layout(
        height=320,
        margin=dict(t=40, b=20, l=20, r=20),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)'
    )
    
    return fig


def create_chart_by_customer(df: pd.DataFrame) -> go.Figure:
    """Graphique: Commandes livrées/non livrées par client (Top 15)"""
    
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


def create_chart_by_employee(df: pd.DataFrame) -> go.Figure:
    """Graphique: Commandes livrées/non livrées par employé"""
    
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


def create_chart_by_month(df: pd.DataFrame) -> go.Figure:
    """Graphique: Évolution mensuelle avec aires empilées"""
    
    df['YearMonth'] = df['Year'].astype(str) + df['Month'].astype(str).str.zfill(2)
    monthly_stats = df.groupby(['YearMonth', 'MonthYear', 'StatutLivraison']).size().reset_index(name='NbCommandes')
    monthly_stats = monthly_stats.sort_values('YearMonth')
    
    fig = go.Figure()
    colors = {'Livrée': '#2ecc71', 'Non livrée': '#f39c12'}
    
    for statut in ['Livrée', 'Non livrée']:
        data = monthly_stats[monthly_stats['StatutLivraison'] == statut]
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


def create_revenue_by_month(df: pd.DataFrame) -> go.Figure:
    """Graphique: CA mensuel avec courbe de commandes"""
    
    df['YearMonth'] = df['Year'].astype(str) + df['Month'].astype(str).str.zfill(2)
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


def create_delivery_rate_by_customer(df: pd.DataFrame) -> go.Figure:
    """Taux de livraison par client (Top 10)"""
    
    customer_stats = df.groupby('CustomerName').agg({
        'OrderID': 'count',
        'IsDelivered': 'sum'
    }).reset_index()
    customer_stats['TauxLivraison'] = (customer_stats['IsDelivered'] / customer_stats['OrderID'] * 100).round(1)
    customer_stats = customer_stats[customer_stats['OrderID'] >= 5]  # Au moins 5 commandes
    customer_stats = customer_stats.sort_values('TauxLivraison', ascending=True).tail(10)
    
    # Couleurs selon le taux
    colors = ['#e74c3c' if x < 80 else '#f39c12' if x < 95 else '#2ecc71' for x in customer_stats['TauxLivraison']]
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        y=customer_stats['CustomerName'],
        x=customer_stats['TauxLivraison'],
        orientation='h',
        marker_color=colors,
        text=customer_stats['TauxLivraison'].apply(lambda x: f"{x:.0f}%"),
        textposition='outside',
        hovertemplate='<b>%{y}</b><br>Taux: %{x:.1f}%<extra></extra>'
    ))
    
    # Ligne de référence à 92.1% (moyenne globale)
    fig.add_vline(x=92.1, line_dash="dash", line_color="#667eea", 
                  annotation_text="Moyenne 92.1%", annotation_position="top")
    
    fig.update_layout(
        title={"text": "📈 Taux de Livraison par Client (Top 10)", "font": {"size": 16}},
        xaxis_title="Taux de livraison (%)",
        xaxis=dict(range=[0, 105]),
        height=350,
        margin=dict(l=150, r=60)
    )
    
    return fig


def create_source_comparison(df: pd.DataFrame) -> go.Figure:
    """Comparaison des sources SQL Server vs Access"""
    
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
        marker_color=colors,
        text=source_stats['Commandes'],
        textposition='outside',
        showlegend=False
    ), row=1, col=1)
    
    fig.add_trace(go.Bar(
        x=source_stats['Source'],
        y=source_stats['CA'],
        marker_color=colors,
        text=source_stats['CA'].apply(lambda x: f"${x:,.0f}"),
        textposition='outside',
        showlegend=False
    ), row=1, col=2)
    
    fig.add_trace(go.Bar(
        x=source_stats['Source'],
        y=source_stats['TauxLivraison'],
        marker_color=colors,
        text=source_stats['TauxLivraison'].apply(lambda x: f"{x:.1f}%"),
        textposition='outside',
        showlegend=False
    ), row=1, col=3)
    
    fig.update_layout(
        title={"text": "🔄 Comparaison SQL Server vs Access", "font": {"size": 16}},
        height=300
    )
    
    return fig


def create_geographic_analysis(df: pd.DataFrame) -> go.Figure:
    """Analyse par pays de livraison (Top 10)"""
    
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


def create_quarterly_analysis(df: pd.DataFrame) -> go.Figure:
    """Analyse par trimestre"""
    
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
        height=350,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5)
    )
    fig.update_traces(textposition='outside')
    
    return fig


def create_monthly_table(df: pd.DataFrame) -> pd.DataFrame:
    """Tableau détaillé par mois/année avec CA"""
    
    df['YearMonth'] = df['Year'].astype(str) + df['Month'].astype(str).str.zfill(2)
    
    monthly = df.groupby(['YearMonth', 'MonthYear']).agg({
        'OrderID': 'count',
        'IsDelivered': 'sum',
        'TotalAmount': 'sum',
        'Freight': 'sum'
    }).reset_index()
    
    monthly.columns = ['YearMonth', 'Mois/Année', 'Total Commandes', 'Livrées', 'CA Total ($)', 'Frais Port ($)']
    monthly['Non Livrées'] = monthly['Total Commandes'] - monthly['Livrées']
    monthly['Taux (%)'] = (monthly['Livrées'] / monthly['Total Commandes'] * 100).round(1)
    monthly['CA Total ($)'] = monthly['CA Total ($)'].apply(lambda x: f"{x:,.2f}")
    monthly['Frais Port ($)'] = monthly['Frais Port ($)'].apply(lambda x: f"{x:,.2f}")
    monthly = monthly.sort_values('YearMonth')
    
    return monthly[['Mois/Année', 'Total Commandes', 'Livrées', 'Non Livrées', 'Taux (%)', 'CA Total ($)', 'Frais Port ($)']]


def create_top_customers_table(df: pd.DataFrame) -> pd.DataFrame:
    """Top 10 clients par CA"""
    
    top_customers = df.groupby('CustomerName').agg({
        'OrderID': 'count',
        'TotalAmount': 'sum',
        'IsDelivered': 'mean'
    }).reset_index()
    
    top_customers.columns = ['Client', 'Nb Commandes', 'CA Total ($)', 'Taux Livraison (%)']
    top_customers['Taux Livraison (%)'] = (top_customers['Taux Livraison (%)'] * 100).round(1)
    top_customers = top_customers.sort_values('CA Total ($)', ascending=False).head(10)
    top_customers['CA Total ($)'] = top_customers['CA Total ($)'].apply(lambda x: f"{x:,.2f}")
    
    return top_customers


def create_top_employees_revenue(df: pd.DataFrame) -> go.Figure:
    """Top 5 Employés par CA généré"""
    
    emp_revenue = df.groupby('EmployeeName').agg({
        'TotalAmount': 'sum',
        'OrderID': 'count',
        'IsDelivered': 'mean'
    }).reset_index()
    emp_revenue.columns = ['Employé', 'CA', 'NbCommandes', 'TauxLivraison']
    emp_revenue = emp_revenue.sort_values('CA', ascending=True).tail(5)
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        y=emp_revenue['Employé'],
        x=emp_revenue['CA'],
        orientation='h',
        marker_color='#667eea',
        text=emp_revenue['CA'].apply(lambda x: f"${x:,.0f}"),
        textposition='outside',
        hovertemplate='<b>%{y}</b><br>CA: $%{x:,.0f}<extra></extra>'
    ))
    
    fig.update_layout(
        title={"text": "🏆 Top 5 Employés par CA", "font": {"size": 16}},
        xaxis_title="Chiffre d'Affaires ($)",
        height=350,
        margin=dict(l=120, r=80)
    )
    
    return fig


def generate_html_dashboard(df: pd.DataFrame, output_file: str = "dashboard.html"):
    """Génère le dashboard complet amélioré en HTML"""
    
    print("🎨 Génération du dashboard amélioré...")
    
    # Créer tous les graphiques
    fig_kpis = create_summary_kpis(df)
    fig_top_emp = create_top_employees_revenue(df)
    fig_delivery_rate = create_delivery_rate_by_customer(df)
    fig_employee = create_chart_by_employee(df)
    fig_quarterly = create_quarterly_analysis(df)
    fig_monthly = create_chart_by_month(df)
    fig_revenue = create_revenue_by_month(df)
    fig_geo = create_geographic_analysis(df)
    fig_source = create_source_comparison(df)
    fig_customer = create_chart_by_customer(df)
    monthly_table = create_monthly_table(df)
    top_customers = create_top_customers_table(df)
    
    # Construire le HTML avec design amélioré
    html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Dashboard BI - Analyse des Livraisons</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        * {{
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
            min-height: 100vh;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 25px;
            border-radius: 15px;
            margin-bottom: 25px;
            text-align: center;
            box-shadow: 0 10px 30px rgba(102, 126, 234, 0.3);
        }}
        .header h1 {{
            margin: 0;
            font-size: 2.2em;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.2);
        }}
        .header p {{
            margin: 8px 0 0 0;
            opacity: 0.9;
            font-size: 1.1em;
        }}
        .dashboard-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 20px;
        }}
        .full-width {{
            grid-column: 1 / -1;
        }}
        .card {{
            background: white;
            border-radius: 15px;
            box-shadow: 0 5px 20px rgba(0,0,0,0.1);
            padding: 20px;
            transition: transform 0.3s ease, box-shadow 0.3s ease;
        }}
        .card:hover {{
            transform: translateY(-5px);
            box-shadow: 0 15px 40px rgba(0,0,0,0.15);
        }}
        .section-title {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 25px;
            border-radius: 10px;
            margin: 30px 0 20px 0;
            font-size: 1.3em;
            box-shadow: 0 5px 15px rgba(102, 126, 234, 0.3);
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
            font-size: 0.95em;
        }}
        th {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 12px 15px;
            text-align: left;
            font-weight: 600;
        }}
        th:first-child {{
            border-radius: 8px 0 0 0;
        }}
        th:last-child {{
            border-radius: 0 8px 0 0;
        }}
        td {{
            padding: 12px 15px;
            border-bottom: 1px solid #eee;
        }}
        tr:hover {{
            background-color: #f8f9ff;
        }}
        tr:last-child td:first-child {{
            border-radius: 0 0 0 8px;
        }}
        tr:last-child td:last-child {{
            border-radius: 0 0 8px 0;
        }}
        .footer {{
            text-align: center;
            padding: 25px;
            color: #666;
            font-size: 0.9em;
            margin-top: 30px;
        }}
        h3 {{
            color: #667eea;
            margin-top: 0;
        }}
        @media (max-width: 1200px) {{
            .dashboard-grid {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 Dashboard BI - Analyse des Livraisons</h1>
        <p>Commandes livrées et non livrées par Client, Employé et Période (MM/AAAA)</p>
        <p>🕐 Généré le: {pd.Timestamp.now().strftime('%d/%m/%Y à %H:%M')}</p>
    </div>
    
    <div class="dashboard-grid">
        <!-- KPIs -->
        <div class="card full-width">
            {fig_kpis.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        
        <!-- Top Employés CA et Taux de livraison -->
        <div class="card">
            {fig_top_emp.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        <div class="card">
            {fig_delivery_rate.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        
        <!-- Evolution mensuelle -->
        <div class="card full-width">
            {fig_monthly.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        
        <!-- CA mensuel -->
        <div class="card full-width">
            {fig_revenue.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        
        <!-- Par Employé et Trimestre -->
        <div class="card">
            {fig_employee.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        <div class="card">
            {fig_quarterly.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        
        <!-- Géographie et Sources -->
        <div class="card">
            {fig_geo.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        <div class="card">
            {fig_source.to_html(full_html=False, include_plotlyjs=False)}
        </div>
        
        <!-- Graphique Client -->
        <div class="card full-width">
            {fig_customer.to_html(full_html=False, include_plotlyjs=False)}
        </div>
    </div>
    
    <div class="section-title">📋 Tableaux Détaillés</div>
    
    <div class="dashboard-grid">
        <!-- Tableau par mois -->
        <div class="card">
            <h3>📅 Détail par Mois/Année (MM/AAAA)</h3>
            {monthly_table.to_html(index=False, classes='table')}
        </div>
        
        <!-- Top clients -->
        <div class="card">
            <h3>🏆 Top 10 Clients par CA</h3>
            {top_customers.to_html(index=False, classes='table')}
        </div>
    </div>
    
    <div class="footer">
        <p>📈 Dashboard généré automatiquement depuis le Data Warehouse <strong>DWH</strong></p>
        <p>🔗 Sources: SQL Server Northwind ({len(df[df['SourceSystem']=='SQL_Northwind'])} commandes) + Access Northwind ({len(df[df['SourceSystem']=='Access_Northwind'])} commandes)</p>
        <p>💡 Survolez les graphiques pour plus de détails • Cliquez sur les légendes pour filtrer</p>
    </div>
</body>
</html>
"""
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"   ✓ Dashboard généré: {output_file}")
    return output_file


def main():
    """Point d'entrée principal"""
    print("=" * 60)
    print("🚀 Génération du Dashboard BI Amélioré")
    print("=" * 60)
    
    # Charger les données
    df = load_dashboard_data()
    
    if df.empty:
        print("❌ Aucune donnée trouvée dans le DWH")
        return
    
    # Afficher un résumé détaillé
    print("\n📊 Résumé des données:")
    print(f"   - Total commandes: {len(df)}")
    print(f"   - Commandes livrées: {df['IsDelivered'].sum()}")
    print(f"   - Commandes non livrées: {len(df) - df['IsDelivered'].sum()}")
    print(f"   - CA Total: ${df['TotalAmount'].sum():,.2f}")
    print(f"   - Panier moyen: ${df['TotalAmount'].mean():,.2f}")
    print(f"   - Nombre de clients: {df['CustomerName'].nunique()}")
    print(f"   - Nombre d'employés: {df['EmployeeName'].nunique()}")
    print(f"   - Pays desservis: {df['ShipCountry'].nunique()}")
    print(f"   - Période: {df['MonthYear'].min()} à {df['MonthYear'].max()}")
    
    # Générer le dashboard HTML
    output_file = generate_html_dashboard(df)
    
    print("\n" + "=" * 60)
    print("✅ Dashboard amélioré prêt!")
    print("=" * 60)
    print(f"\n👉 Ouvrez le fichier: {output_file}")
    
    # Ouvrir automatiquement dans le navigateur
    import webbrowser
    import os
    webbrowser.open('file://' + os.path.realpath(output_file))


if __name__ == "__main__":
    main()
