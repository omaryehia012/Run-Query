#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pyOTBI - Python Library for Oracle Transactional Business Intelligence (OTBI)

This library provides a Python interface to Oracle Cloud Fusion Applications 
Oracle Transactional Business Intelligence (OTBI) through its SOAP web services.

Author: Harry Snart (Original)
Modified: [Your Name]

Note: It is not best practice to enter passwords in plain text. Consider using
projects such as Keyring for more secure credential management.
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import base64
import io
import xmltodict
import re
from typing import Dict, List, Optional, Union
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class OTBIError(Exception):
    """Base exception class for OTBI-related errors."""
    pass

class AuthenticationError(OTBIError):
    """Raised when authentication fails."""
    pass

class QueryError(OTBIError):
    """Raised when a query fails to execute."""
    pass

class OTBI:
    """
    Main class for interacting with Oracle Transactional Business Intelligence.
    
    This class provides methods to connect to OTBI and execute various types of
    queries and operations.
    """
    
    def __init__(self, host: str, user: str, password: str):
        """
        Initialize the OTBI connection.
        
        Args:
            host (str): The OTBI server host URL
            user (str): Username for authentication
            password (str): Password for authentication
        """
        self.host = host.rstrip('/')  # Remove trailing slash if present
        self.user = user
        self.password = password
        self._session_id = None
        logger.info(f"Initialized OTBI connection for user: {user}")
    
    def _get_session_id(self) -> str:
        """
        Get a new session ID from the OTBI server.
        
        Returns:
            str: Session ID for authentication
            
        Raises:
            AuthenticationError: If authentication fails
        """
        try:
            url = f"{self.host}/analytics-ws/saw.dll?SoapImpl=nQSessionService"
            body = f'''
            <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:v12="urn://oracle.bi.webservices/v12">
               <soapenv:Header/>
               <soapenv:Body>
                  <v12:logon>
                     <v12:name>{self.user}</v12:name>
                     <v12:password>{self.password}</v12:password>
                  </v12:logon>
               </soapenv:Body>
            </soapenv:Envelope>
            '''
            headers = {'content-type': 'text/xml; charset=UTF-8'}
            
            response = requests.post(url, data=body, headers=headers)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'xml')
            session_id = str(soup.text).strip()
            
            if not session_id:
                raise AuthenticationError("Failed to obtain session ID")
                
            return session_id
            
        except requests.exceptions.RequestException as e:
            raise AuthenticationError(f"Failed to connect to OTBI server: {str(e)}")
    
    def _make_soap_request(self, endpoint: str, body: str) -> requests.Response:
        """
        Make a SOAP request to the OTBI server.
        
        Args:
            endpoint (str): The SOAP endpoint to call
            body (str): The SOAP request body
            
        Returns:
            requests.Response: The server response
            
        Raises:
            OTBIError: If the request fails
        """
        try:
            url = f"{self.host}/analytics-ws/saw.dll?SoapImpl={endpoint}"
            headers = {'content-type': 'text/xml; charset=UTF-8'}
            
            response = requests.post(url, data=body, headers=headers)
            response.raise_for_status()
            
            return response
            
        except requests.exceptions.RequestException as e:
            raise OTBIError(f"SOAP request failed: {str(e)}")
    
    def get_current_user(self) -> Dict[str, str]:
        """
        Get details about the currently logged-in user.
        
        Returns:
            Dict[str, str]: Dictionary containing user details
            
        Raises:
            OTBIError: If the request fails
        """
        try:
            session_id = self._get_session_id()
            body = f'''
            <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:v12="urn://oracle.bi.webservices/v12">
               <soapenv:Header/>
               <soapenv:Body>
                  <v12:getCurUser>
                     <v12:sessionID>{session_id}</v12:sessionID>
                  </v12:getCurUser>
               </soapenv:Body>
            </soapenv:Envelope>
            '''
            
            response = self._make_soap_request('nQSessionService', body)
            soup = BeautifulSoup(response.content, 'xml')
            
            return {'username': str(soup.text).strip()}
            
        except Exception as e:
            raise OTBIError(f"Failed to get current user: {str(e)}")
    
    def logical_sql_to_pandas(self, sql: str) -> pd.DataFrame:
        """
        Execute a logical SQL query and return results as a pandas DataFrame.
        
        Args:
            sql (str): The logical SQL query to execute
            
        Returns:
            pd.DataFrame: Query results
            
        Raises:
            QueryError: If the query fails to execute
        """
        try:
            session_id = self._get_session_id()
            
            # Clean up the SQL query - remove any existing XML escaping
            sql = sql.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"').replace('&apos;', "'")
            
            body = f'''
            <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:v10="urn://oracle.bi.webservices/v10">
               <soapenv:Header/>
               <soapenv:Body>
                  <v10:executeSQLQuery>
                     <v10:sql><![CDATA[{sql}]]></v10:sql>
                     <v10:outputFormat>text/csv</v10:outputFormat>
                     <v10:executionOptions>
                        <v10:async></v10:async>
                        <v10:maxRowsPerPage></v10:maxRowsPerPage>
                        <v10:refresh></v10:refresh>
                        <v10:presentationInfo></v10:presentationInfo>
                        <v10:type></v10:type>
                     </v10:executionOptions>
                     <v10:sessionID>{session_id}</v10:sessionID>
                  </v10:executeSQLQuery>
               </soapenv:Body>
            </soapenv:Envelope>
            '''
            
            response = self._make_soap_request('xmlViewService', body)
            
            # Parse the response
            try:
                data = xmltodict.parse(response.text)
                
                # Check for SOAP Fault
                if 'soap:Fault' in data['soap:Envelope']['soap:Body']:
                    fault = data['soap:Envelope']['soap:Body']['soap:Fault']
                    error_msg = fault.get('faultstring', 'Unknown error')
                    if 'detail' in fault and 'sawsoape:Error' in fault['detail']:
                        error_msg = fault['detail']['sawsoape:Error'].get('sawsoape:Message', error_msg)
                    raise QueryError(f"OTBI Server Error: {error_msg}")
                
                rowset = data['soap:Envelope']['soap:Body']['sawsoap:executeSQLQueryResult']['sawsoap:return']['sawsoap:rowset']
                result_data = xmltodict.parse(rowset)
                
                # Handle empty results
                if 'Row' not in result_data['rowset']:
                    # Return empty DataFrame with appropriate columns
                    return pd.DataFrame()
                
                # Ensure single-row responses are wrapped in a list
                rows = result_data['rowset']['Row']
                if isinstance(rows, dict):
                    rows = [rows]

                df = pd.DataFrame(rows)

                
                # Map generic column names to meaningful names if needed
                if all(col.startswith('Column') for col in df.columns):
                    # Add your column mapping logic here
                    pass
                
                return df
                
            except KeyError as e:
                raise QueryError(f"Failed to parse OTBI response: {str(e)}")
                
        except Exception as e:
            raise QueryError(f"Failed to execute SQL query: {str(e)}")
    
    def list_subject_areas(self) -> pd.DataFrame:
        """
        Get a list of available subject areas.
        
        Returns:
            pd.DataFrame: DataFrame containing subject area information
            
        Raises:
            OTBIError: If the request fails
        """
        try:
            session_id = self._get_session_id()
            body = f'''
            <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:v10="urn://oracle.bi.webservices/v10">
               <soapenv:Header/>
               <soapenv:Body>
                  <v10:getSubjectAreas>
                     <v10:sessionID>{session_id}</v10:sessionID>
                  </v10:getSubjectAreas>
               </soapenv:Body>
            </soapenv:Envelope>
            '''
            
            response = self._make_soap_request('metadataService', body)
            data = xmltodict.parse(response.text)
            
            subject_areas = data['soap:Envelope']['soap:Body']['sawsoap:getSubjectAreasResult']['sawsoap:subjectArea']
            
            # Extract information
            areas = []
            for area in subject_areas:
                areas.append({
                    'name': area['sawsoap:name'],
                    'display_name': area['sawsoap:displayName'],
                    'description': area['sawsoap:description']
                })
            
            return pd.DataFrame(areas)
            
        except Exception as e:
            raise OTBIError(f"Failed to list subject areas: {str(e)}")
    
    def search_user(self, user_account: str) -> Dict[str, str]:
        """
        Search for user account details.
        
        Args:
            user_account (str): The user account to search for
            
        Returns:
            Dict[str, str]: Dictionary containing user details
            
        Raises:
            OTBIError: If the request fails
        """
        try:
            session_id = self._get_session_id()
            body = f'''
            <soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:v10="urn://oracle.bi.webservices/v10">
               <soapenv:Header/>
               <soapenv:Body>
                  <v10:getAccounts>
                     <v10:account>
                        <v10:name>{user_account}</v10:name>
                        <v10:accountType></v10:accountType>
                        <v10:guid></v10:guid>
                        <v10:displayName></v10:displayName>
                     </v10:account>
                     <v10:sessionID>{session_id}</v10:sessionID>
                  </v10:getAccounts>
               </soapenv:Body>
            </soapenv:Envelope>
            '''
            
            response = self._make_soap_request('securityService', body)
            data = xmltodict.parse(response.text)
            
            account_details = data['soap:Envelope']['soap:Body']['sawsoap:getAccountsResult']['sawsoap:accountDetails']
            
            return {
                'name': account_details['sawsoap:name'],
                'account_type': account_details['sawsoap:accountType'],
                'guid': account_details['sawsoap:guid'],
                'display_name': account_details['sawsoap:displayName']
            }
            
        except Exception as e:
            raise OTBIError(f"Failed to search user: {str(e)}")

# For backward compatibility
connect = OTBI