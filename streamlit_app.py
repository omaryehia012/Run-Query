import streamlit as st
import pandas as pd
import io
from io import BytesIO
from datetime import datetime
from app.pyOTBI import OTBI
from app.FusionQuery import FusionSOAPClient
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json
import base64
import requests
import base64
from io import BytesIO
import sys
import os

# Add the app directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

try:
    from pyOTBI import OTBI
    from FusionQuery import FusionSOAPClient
except ImportError:
    st.error("Could not import required modules. Please ensure pyOTBI.py and FusionQuery.py are in the app/ directory.")
    st.stop()

# Page configuration
st.set_page_config(
    page_title="OTBI & Fusion Query Runner",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
    <style>
    .stButton>button {
        background-color: #1f77b4;
        color: white;
        font-weight: bold;
        border: none;
        border-radius: 5px;
        padding: 0.5rem 1rem;
        margin: 0.25rem;
    }
    .stButton>button:hover {
        background-color: #45a049;
    }
    .query-box {
        border: 2px solid #1f77b4;
        border-radius: 5px;
        padding: 10px;
        background-color: #f8f9fa;
    }
    .success-message {
        color: #28a745;
        font-weight: bold;
    }
    .error-message {
        color: #dc3545;
        font-weight: bold;
    }
    </style>
""", unsafe_allow_html=True)

# Initialize session state
if 'query_results' not in st.session_state:
    st.session_state.query_results = None
if 'query_type' not in st.session_state:
    st.session_state.query_type = "OTBI"
if 'connection_status' not in st.session_state:
    st.session_state.connection_status = {"otbi": False, "fusion": False}

# Hardcoded credentials
otbi_host = "https://eenp.fa.em3.oraclecloud.com"
otbi_user = "TMR_INTEG"
otbi_password = "Welcome2023_2024"
fusion_host = "https://eenp.fa.em3.oraclecloud.com"
fusion_user = "TMR_INTEG"
fusion_password = "Welcome2023_2024"
report_path = "/Custom/TempAI/GenericSQLDataReport.xdo"

# Instantiate clients
try:
    otbi_client = OTBI(otbi_host, otbi_user, otbi_password)
    user_info = otbi_client.get_current_user()
    st.session_state.connection_status["otbi"] = True
except Exception as e:
    st.session_state.connection_status["otbi"] = False

try:
    fusion_soap_url = f"{fusion_host}/xmlpserver/services/ExternalReportWSSService"
    fusion_client = FusionSOAPClient(fusion_soap_url, fusion_user, fusion_password)
    st.session_state.connection_status["fusion"] = True
except Exception as e:
    st.session_state.connection_status["fusion"] = False

# Main content area
st.title("🚀 OTBI & Fusion Query Runner")
st.markdown("---")

# Query type selection
col1, col2 = st.columns(2)
with col1:
    query_type = st.radio("Select Query Type:", ["OTBI", "Fusion SOAP"], horizontal=True)
    st.session_state.query_type = query_type

with col2:
    # Show connection status
    otbi_status = "🟢 Connected" if st.session_state.connection_status.get("otbi") else "🔴 Not Connected"
    fusion_status = "🟢 Connected" if st.session_state.connection_status.get("fusion") else "🔴 Not Connected"
    
    st.info(f"**OTBI Status:** {otbi_status}  \n**Fusion Status:** {fusion_status}")

# Query input section
st.markdown("### 📝 Query Input")

if query_type == "OTBI":
    st.info("💡 **OTBI Query**: Use standard SQL syntax for Oracle Transactional Business Intelligence")
    example_query = """SELECT 
    "General Ledger - Journals Real Time"."Ledger Name" AS "Ledger Name",
    "General Ledger - Journals Real Time"."Journal Date" AS "Journal Date",
    "General Ledger - Journals Real Time"."Journal Line Net Amount" AS "Journal Line Net Amount"
FROM "General Ledger - Journals Real Time"
WHERE "General Ledger - Journals Real Time"."Journal Date" >= DATE '2024-01-01'"""
else:
    st.info("💡 **Fusion SOAP Query**: Use PL-SQL syntax for your custom report")
    example_query = """SELECT 
    ledger_name,
    business_unit_name,
    entered_amount,
    accounting_date
FROM gl_journals
WHERE accounting_date >= TRUNC(SYSDATE) - 30"""

# Query input with syntax highlighting
query_input = st.text_area(
    "Enter your SQL query:",
    value=example_query,
    height=200,
    key="query_input",
    help="Write your SQL query here. Use the example as a reference."
)

# Action buttons
col1, col2, col3 = st.columns([1, 1, 2])

with col1:
    run_query = st.button("🚀 Run Query", type="primary", key="run_query_btn")

with col2:
    clear_results = st.button("🗑️ Clear Results", key="clear_results_main_btn")

# Query execution
if run_query:
    if not query_input.strip():
        st.error("❌ Please enter a query")
    else:
        try:
            with st.spinner(f"🔄 Executing {query_type} query..."):
                if query_type == "OTBI":
                    if not st.session_state.connection_status.get("otbi"):
                        st.error("❌ OTBI connection not established. Please configure connection in sidebar.")
                        st.stop()
                    try:
                        otbi_client = OTBI(otbi_host, otbi_user, otbi_password)
                        df = otbi_client.logical_sql_to_pandas(query_input)
                    except Exception as e:
                        st.error(f"❌ OTBI query execution failed: {str(e)}")
                        st.stop()
                    
                else:  # Fusion SOAP
                    if not st.session_state.connection_status.get("fusion"):
                        st.error("❌ Fusion connection not established. Please configure connection in sidebar.")
                        st.stop()
                    
                    fusion_soap_url = f"{fusion_host}/xmlpserver/services/ExternalReportWSSService"
                    fusion_client = FusionSOAPClient(fusion_soap_url, fusion_user, fusion_password)
                                        
                    df = fusion_client.run_report(report_path, queries={"query1": query_input})
                    
                    # 🔽 Remove technical columns if present
                    columns_to_drop = ["QUERY1", "QUERY2", "QUERY3"]
                    df = df.drop(columns=[col for col in columns_to_drop if col in df.columns], errors='ignore')
                
                st.session_state.query_results = df
                st.success(f"✅ Query executed successfully! Retrieved {len(df)} rows and {len(df.columns)} columns.")
                
        except Exception as e:
            st.error(f"❌ Query execution failed: {str(e)}")
            st.session_state.query_results = None

if clear_results:
    st.session_state.query_results = None
    st.rerun()

# Results display section
if 'query_results' in st.session_state and st.session_state.query_results is not None:
    st.markdown("---")
    st.markdown("### 📊 Query Results")
    
    # Display summary statistics
    df = st.session_state.query_results
    st.info(f"✅ Query executed successfully! Retrieved {len(df)} rows and {len(df.columns)} columns.")
    
    # Display the data using HTML table to avoid pyarrow issues
    st.markdown("#### 📋 Data Preview")
    try:
        # Try to display first 1000 rows using HTML
        if len(df) > 1000:
            st.warning(f"⚠️ Showing first 1000 rows out of {len(df)} total rows")
            display_df = df.head(1000)
        else:
            display_df = df
            
        # Convert to HTML table
        display_df = display_df.fillna(" ")
        html_table = display_df.to_html(index=False, escape=False, classes='dataframe', max_cols=None)

        custom_css = """
        <style>
        .dataframe {
        border-collapse: collapse;
        width: 100%;
        font-family: 'Segoe UI', Tahoma, sans-serif;
        font-size: 13px;
        color: #333;
        border-radius: 8px;
        overflow: hidden;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }

        .dataframe th {
        background-color: #004080;
        color: #fff;
        text-align: center;
        padding: 10px;
        position: sticky;
        top: 0;
        z-index: 2;
        }

        .dataframe td {
        text-align: left;
        padding: 8px;
        border-bottom: 1px solid #ddd;
        }

        .dataframe tr:nth-child(even) {
        background-color: #f9f9f9;
        }

        .dataframe tr:hover {
        background-color: #eef5ff;
        }

        .dataframe td:lang(ar),
        .dataframe th:lang(ar) {
        direction: rtl;
        text-align: right;
        font-family: 'Segoe UI', Tahoma, 'Noto Naskh Arabic', sans-serif;
        }
        </style>
        """

        st.components.v1.html(f"""
            {custom_css}
            <div style="overflow-x: auto; max-height: 500px; overflow-y: auto; border-radius: 8px;">
                {html_table}
            </div>
        """, height=500, scrolling=True)
        
    except Exception as e:
        st.error(f"❌ Display error: {str(e)}")
        # Fallback: show basic info about the data
        st.write(f"Data shape: {df.shape}")
        st.write("Column names:")
        st.write(list(df.columns))
        st.write("First few rows:")
        for i, row in df.head(5).iterrows():
            st.write(f"Row {i}: {dict(row)}")
    
    # Download button
    st.markdown("#### 💾 Download Data")
    col1, col2 = st.columns(2)
    
    with col1:
        # Convert DataFrame to CSV for download
        try:
            csv = df.to_csv(index=False)
            st.download_button(
                label="📥 Download as CSV",
                data=csv,
                file_name=f"query_results_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        except Exception as e:
            st.error(f"❌ CSV export failed: {str(e)}")
    
    with col2:
        # Convert DataFrame to Excel for download
        try:
            excel_buffer = io.BytesIO()
            df.to_excel(excel_buffer, index=False, sheet_name='Query Results')
            excel_data = excel_buffer.getvalue()
            st.download_button(
                label="📊 Download as Excel",
                data=excel_data,
                file_name=f"query_results_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
        except Exception as e:
            st.error(f"❌ Excel export failed: {str(e)}")
    
    # Display column information using basic approach
    with st.expander("ℹ️ Column Information"):
        st.markdown("#### 📊 Column Details")
        try:
            col_info = []
            for col in df.columns:
                col_info.append({
                    'Column Name': col,
                    'Data Type': str(df[col].dtype),
                    'Non-Null Count': df[col].count(),
                    'Null Count': df[col].isnull().sum()
                })
            
            col_df = pd.DataFrame(col_info)
            st.write(f"Total columns: {len(df.columns)}")
            st.write(f"Total rows: {len(df)}")
            
            # Display as markdown table
            col_md = col_df.to_markdown(index=False)
            st.markdown(col_md)
            
        except Exception as e:
            st.error(f"❌ Column info display failed: {str(e)}")
            # Basic fallback
            st.write("Columns:", list(df.columns))
            st.write("Data types:", [str(df[col].dtype) for col in df.columns])
    
    # Display basic statistics using basic approach
    with st.expander("📈 Basic Statistics"):
        st.markdown("#### 🔢 Numeric Columns Statistics")
        try:
            numeric_cols = df.select_dtypes(include=['int64', 'float64']).columns
            if len(numeric_cols) > 0:
                stats_df = df[numeric_cols].describe()
                st.write(f"Numeric columns: {len(numeric_cols)}")
                
                # Display as markdown table
                stats_md = stats_df.round(2).to_markdown()
                st.markdown(stats_md)
            else:
                st.info("No numeric columns found in the data.")
        except Exception as e:
            st.error(f"❌ Statistics display failed: {str(e)}")
            st.info("Unable to generate statistics due to display limitations.")
    
    # Clear results button
    st.markdown("---")
    if st.button("🗑️ Clear Results", key="clear_results_section_btn"):
        st.session_state.query_results = None
        st.rerun()

# Footer
st.markdown("---")
st.markdown("*💡 Tip: Use the download buttons above to save your query results for further analysis.*")

# Add custom JavaScript for better UX
st.markdown("""
    <script>
    // Auto-resize text areas
    const textareas = document.querySelectorAll('textarea');
    textareas.forEach(textarea => {
        textarea.addEventListener('input', function() {
            this.style.height = 'auto';
            this.style.height = this.scrollHeight + 'px';
        });
    });
    </script>
""", unsafe_allow_html=True)