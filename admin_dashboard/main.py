import streamlit as st
import pandas as pd
import requests
import plotly.express as px
import os

# Configuration
API_URL = os.getenv("API_URL", "http://localhost:8000/api/v1")

st.set_page_config(
    page_title="Premium Meat Analytics",
    page_icon="🥩",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom High-End CSS
st.markdown("""
    <style>
    /* Main Background & Font */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    
    .main {
        background: radial-gradient(circle at top right, #1a1c2c, #0d0e12);
        color: #e0e0e0;
    }

    /* Glassmorphism Card Effect */
    .stMetric, .metric-card {
        background: rgba(255, 255, 255, 0.03);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.05);
        border-radius: 12px;
        padding: 20px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
        transition: transform 0.3s ease;
    }
    
    .stMetric:hover {
        transform: translateY(-5px);
        border-color: rgba(255, 75, 75, 0.3);
    }
    
    /* Sidebar Styling */
    section[data-testid="stSidebar"] {
        background-color: rgba(13, 14, 18, 0.95);
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    /* Headers */
    h1, h2, h3 {
        font-weight: 800 !important;
        letter-spacing: -0.5px;
    }
    
    .main-title {
        background: linear-gradient(90deg, #FF4B4B, #FF9F4B);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 3rem !important;
        margin-bottom: 2rem !important;
    }
    
    /* Tabs Styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
        background-color: transparent;
    }

    .stTabs [data-baseweb="tab"] {
        height: 50px;
        white-space: pre-wrap;
        background-color: transparent;
        border-radius: 4px 4px 0px 0px;
        gap: 1px;
        padding-top: 10px;
        padding-bottom: 10px;
    }

    .stTabs [aria-selected="true"] {
        background-color: rgba(255, 75, 75, 0.1) !important;
        border-bottom: 2px solid #FF4B4B !important;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown('<h1 class="main-title">🥩 Intelligence Platform</h1>', unsafe_allow_html=True)

# Sidebar
st.sidebar.header("Navigation")
page = st.sidebar.radio("Go to", ["Executive Overview", "Partner Insights", "Credit Risk Monitor", "Operations"])

def fetch_data(endpoint, params=None):
    try:
        response = requests.get(f"{API_URL}{endpoint}", params=params)
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Error fetching data: {response.status_code}")
            return None
    except Exception as e:
        st.error(f"Connection Error: {str(e)}")
        return None

if page == "Executive Overview":
    st.header("🏢 Executive Command Center")
    
    # 1. KPI Cards (MoM Growth)
    metrics = fetch_data("/analytics/performance")
    
    if metrics:
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "Total Revenue (30d)", 
                f"${metrics['revenue']['value']:,.0f}", 
                f"{metrics['revenue']['growth']}%",
                delta_color="normal"
            )
        with col2:
            st.metric(
                "Total Orders (30d)", 
                f"{metrics['orders']['value']}", 
                f"{metrics['orders']['growth']}%",
                delta_color="normal"
            )
        with col3:
            st.metric(
                "Avg Order Value", 
                f"${metrics['aov']['value']:,.2f}", 
                f"{metrics['aov']['growth']}%",
                delta_color="normal"
            )
        with col4:
            st.metric(
                "Active Partners", 
                f"{metrics['active_partners']}", 
                help="Unique B2B partners who ordered in last 30 days"
            )
    else:
        st.warning("Could not load KPI metrics.")

    st.markdown("---")
    
    # 2. Tabs for Deep Dive
    tab1, tab2, tab3 = st.tabs(["📊 Sales Trends", "🍔 Product Performance", "🌍 Geographic Distribution"])
    
    with tab1:
        c1, c2 = st.columns([3, 1])
        with c2:
            st.markdown("### ⏲️ Filter")
            days = st.select_slider("Select Timeline", options=[7, 14, 30, 60, 90], value=30)
        
        data = fetch_data("/analytics/sales/trends", params={"days": days})
        
        if data:
            df = pd.DataFrame(data)
            if not df.empty:
                # Area Chart for Revenue
                fig = px.area(
                    df, x='date', y='total_sales', 
                    title="Revenue Trajectory",
                    markers=True,
                    template="plotly_dark",
                    color_discrete_sequence=["#FF4B4B"]
                )
                fig.update_layout(
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    xaxis_title="",
                    yaxis_title="Revenue ($)",
                    margin=dict(l=0, r=0, t=40, b=0)
                )
                st.plotly_chart(fig, use_container_width=True)
                
                # Bar Chart for Order Volume
                fig2 = px.bar(
                    df, x='date', y='order_count', 
                    title="Daily Orders Volume",
                    template="plotly_dark",
                    color_discrete_sequence=["#FF9F4B"]
                )
                fig2.update_layout(
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    xaxis_title="",
                    yaxis_title="Orders"
                )
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.info("No sales data available for this range.")
                
    with tab2:
        top_products = fetch_data("/analytics/products/top", params={"limit": 15})
        
        if top_products:
            df_prod = pd.DataFrame(top_products)
            
            c1, c2 = st.columns([2, 1])
            
            with c1:
                # Treemap
                fig_tree = px.treemap(
                    df_prod, 
                    path=['name'], 
                    values='revenue',
                    color='revenue',
                    color_continuous_scale='Reds',
                    template="plotly_dark",
                    title="Product Revenue Dominance"
                )
                fig_tree.update_layout(
                    margin=dict(t=50, l=10, r=10, b=10),
                    paper_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig_tree, use_container_width=True)
                
            with c2:
                st.markdown("### 🏆 Top Sellers")
                st.dataframe(
                    df_prod.style.format({"revenue": "${:,.2f}", "units": "{:,.0f}"}),
                    use_container_width=True,
                    hide_index=True
                )
    
    with tab3:
        st.subheader("Revenue by City")
        location_data = fetch_data("/analytics/sales/locations")
        if location_data:
            df_loc = pd.DataFrame(location_data)
            if not df_loc.empty:
                fig_loc = px.bar(
                    df_loc, x='city', y='revenue',
                    title="Revenue Heatmap by City",
                    template="plotly_dark",
                    color='revenue',
                    color_continuous_scale='Reds'
                )
                st.plotly_chart(fig_loc, use_container_width=True)
            else:
                st.info("No location data available.")

elif page == "Partner Insights":
    st.header("🤝 Partner Intelligence")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("Customer Segments")
        segments = fetch_data("/analytics/customers/segments")
        if segments:
            df_seg = pd.DataFrame(list(segments.items()), columns=['Segment', 'Count'])
            fig_seg = px.pie(df_seg, values='Count', names='Segment', hole=0.4, 
                             color_discrete_sequence=px.colors.qualitative.Pastel)
            st.plotly_chart(fig_seg, use_container_width=True)
            
    with col2:
        st.subheader("Top Customers by LTV")
        top_ltv = fetch_data("/analytics/customers/top-by-ltv", params={"limit": 10})
        if top_ltv:
            df_ltv = pd.DataFrame(top_ltv)
            st.dataframe(
                df_ltv.style.format({"ltv": "${:,.2f}"}),
                use_container_width=True,
                hide_index=True
            )
            
            fig_ltv = px.bar(
                df_ltv, x='name', y='ltv',
                title="Customer Lifetime Value",
                template="plotly_dark",
                color_discrete_sequence=["#FF4B4B"]
            )
            st.plotly_chart(fig_ltv, use_container_width=True)

elif page == "Credit Risk Monitor":
    st.header("⚠️ B2B Credit Risk")
    st.markdown("Monitoring partners approaching their credit limits.")
    
    threshold = st.slider("Credit Usage Threshold (%)", 50, 100, 80)
    
    data = fetch_data("/analytics/risk", params={"threshold_percent": threshold/100})
    
    if data:
        df = pd.DataFrame(data)
        if not df.empty:
            # High level metrics
            total_risk = df['current_balance'].sum()
            count_risky = len(df)
            
            c1, c2 = st.columns(2)
            c1.metric("At-Risk Capital", f"${total_risk:,.2f}")
            c2.metric("Partners Required Attention", f"{count_risky}")
            
            # Table with coloring
            st.subheader("Partners List")
            
            # Custom styling
            def highlight_risk(val):
                color = 'red' if val > 90 else 'orange'
                return f'color: {color}'

            st.dataframe(
                df[['name', 'usage_percent', 'current_balance', 'credit_limit', 'status']].style.applymap(highlight_risk, subset=['usage_percent']),
                use_container_width=True
            )
            
            # Scatter plot
            fig = px.scatter(
                df, 
                x='credit_limit', 
                y='current_balance', 
                size='usage_percent',
                color='usage_percent',
                template="plotly_dark",
                color_continuous_scale='OrRd',
                hover_name='name',
                title="Exposure Concentration Map"
            )
            fig.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True)
            
        else:
            st.success("No partners currently exceed this risk threshold.")

elif page == "Operations":
    st.header("🚚 Operational Status")
    
    data = fetch_data("/analytics/operations/status")
    
    if data:
        df = pd.DataFrame(list(data.items()), columns=['Status', 'Count'])
        
        c1, c2 = st.columns(2)
        
        with c1:
            st.subheader("Order Flow")
            fig = px.pie(df, values='Count', names='Status', hole=0.4)
            st.plotly_chart(fig)
            
        with c2:
            st.subheader("Queues")
            st.dataframe(df)
            
            # Action items
            pending = data.get('pending', 0)
            if pending > 0:
                st.warning(f"⚠️ {pending} orders Pending Approval")
            
            packed = data.get('packed', 0)
            if packed > 0:
                st.info(f"📦 {packed} orders ready for Delivery")

    st.markdown("---")
    
    # New Operations Insights
    c1, c2 = st.columns(2)
    
    with c1:
        st.subheader("📦 Inventory Health")
        inv_data = fetch_data("/analytics/inventory/health")
        if inv_data:
            df_inv = pd.DataFrame(inv_data)
            if not df_inv.empty:
                def color_status(val):
                    if val == 'critical': return 'background-color: #660000'
                    if val == 'low': return 'background-color: #664400'
                    return 'background-color: #003300'

                st.dataframe(
                    df_inv.style.applymap(color_status, subset=['status']),
                    use_container_width=True,
                    hide_index=True
                )
        
    with c2:
        st.subheader("⏱️ Logistics Performance")
        fulfillment = fetch_data("/analytics/fulfillment/avg-time")
        if fulfillment:
            st.metric("Avg. Fulfillment Time", f"{fulfillment['avg_hours']} hours")
            
            st.write("Fulfillment time measures the average duration from order creation to 'Delivered' status.")
            if fulfillment['avg_hours'] > 48:
                st.error("Logistics bottleneck detected! Average fulfillment time exceeds 48 hours.")
            elif fulfillment['avg_hours'] > 24:
                st.warning("Delivery times are slightly elevated.")
            else:
                st.success("Logistics operating within peak efficiency targets.")
