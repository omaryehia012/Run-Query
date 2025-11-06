# Streamlit App Runner for OTBI & Fusion Query Tool

This Streamlit application provides a user-friendly interface to run queries against Oracle Transactional Business Intelligence (OTBI) and Fusion SOAP APIs.

## Features

- **Dual Query Support**: Run both OTBI logical SQL and Fusion SOAP PL-SQL queries
- **Connection Management**: Easy configuration and testing of database connections
- **Interactive Query Editor**: Syntax-highlighted SQL editor with examples
- **Data Visualization**: View query results in an interactive data table
- **Export Options**: Download results in CSV, Excel, or JSON formats
- **Real-time Feedback**: Connection status indicators and query execution progress
- **Parameter Support**: Add custom parameters for Fusion SOAP queries

## Installation

1. Install the required dependencies:
```bash
pip install -r app/requirements.txt
```

2. Run the Streamlit app:
```bash
streamlit run streamlit_app.py
```

Or use the provided PowerShell script:
```powershell
.\run_streamlit.ps1
```

## Usage

### OTBI Queries
- Configure your OTBI connection in the sidebar
- Select "OTBI" as the query type
- Enter your logical SQL query
- Click "Run Query" to execute

### Fusion SOAP Queries
- Configure your Fusion connection in the sidebar
- Select "Fusion SOAP" as the query type
- Enter your PL-SQL query
- Optionally add query parameters
- Click "Run Query" to execute

### Download Results
- Use the download buttons to export results in CSV, Excel, or JSON format
- Files are automatically named with timestamps

## Configuration

Default connection settings are pre-configured but can be modified:
- **OTBI Host**: Oracle Fusion OTBI server URL
- **Username**: Your Oracle Fusion username
- **Password**: Your Oracle Fusion password
- **Report Path**: Path to your custom Fusion report (for SOAP queries)

## Security Notes

- Credentials are stored in session state only during the app runtime
- Consider using environment variables or secure credential management for production
- Always use HTTPS connections for production environments

## Troubleshooting

### Connection Issues
- Verify your Oracle Fusion credentials
- Check network connectivity to Oracle servers
- Ensure proper firewall and proxy settings

### Query Execution Issues
- Validate SQL syntax for the chosen query type
- Check parameter names and values for Fusion queries
- Review Oracle Fusion documentation for supported SQL syntax

### Performance Issues
- Add date filters to limit result sets
- Use pagination for large result sets
- Consider indexing strategies for frequently used queries