import base64
import requests
import pandas as pd
from io import StringIO
from lxml import etree as ET
from typing import Dict, Optional


class FusionSOAPClient:
    """
    A reusable framework to run Oracle Fusion SQL-based reports via SOAP API.
    """

    def __init__(self, endpoint_url: str, username: str, password: str):
        self.endpoint_url = endpoint_url
        self.username = username
        self.password = password

    @staticmethod
    def _encode_query_base64(query: str) -> str:
        """Encode SQL query in Base64."""
        return base64.b64encode(query.strip().encode("utf-8")).decode("utf-8")

    def _build_soap_request(self, report_path: str, queries: Dict[str, str]) -> str:
        """Build SOAP request payload for the given report and queries."""
        param_xml = ""
        for param_name, query in queries.items():
            encoded_query = self._encode_query_base64(query)
            param_xml += f"""
            <pub:item>
                <pub:name>{param_name}</pub:name>
                <pub:values><pub:item>{encoded_query}</pub:item></pub:values>
            </pub:item>"""

        soap_body = f"""<?xml version="1.0" encoding="UTF-8"?>
        <soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
                       xmlns:pub="http://xmlns.oracle.com/oxp/service/PublicReportService">
            <soap:Header/>
            <soap:Body>
                <pub:runReport>
                    <pub:reportRequest>
                        <pub:reportAbsolutePath>{report_path}</pub:reportAbsolutePath>
                        <pub:parameterNameValues>
                            {param_xml}
                        </pub:parameterNameValues>
                        <pub:sizeOfDataChunkDownload>-1</pub:sizeOfDataChunkDownload>
                        <pub:attributeFormat>csv</pub:attributeFormat>
                    </pub:reportRequest>
                </pub:runReport>
            </soap:Body>
        </soap:Envelope>"""
        return soap_body

    def run_report(self, report_path: str, queries: Dict[str, str], timeout: int = 360) -> pd.DataFrame:
        """
        Execute a Fusion SOAP report and return results as a pandas DataFrame.
        """
        payload = self._build_soap_request(report_path, queries)
        headers = {"Content-Type": "application/soap+xml; charset=utf-8"}

        response = requests.post(
            self.endpoint_url,
            headers=headers,
            data=payload.encode("utf-8"),
            auth=(self.username, self.password),
            timeout=timeout,
        )

        if response.status_code != 200:
            # Try to parse the SOAP fault for a more detailed error message
            try:
                root = ET.fromstring(response.content)
                fault_string_elem = root.find(".//faultstring")
                if fault_string_elem is not None:
                    raise Exception(f"SOAP Fault: {fault_string_elem.text}")
            except ET.ParseError:
                # If parsing fails, fall back to the raw response text
                pass
            
            # Raise an exception with the full response text for debugging
            raise Exception(f"SOAP Error {response.status_code}: {response.text}")

        root = ET.fromstring(response.content)
        report_bytes_elem = root.xpath("//*[local-name()='reportBytes']")
        if not report_bytes_elem or not report_bytes_elem[0].text:
            raise Exception("No report data found in response.")

        # Decode CSV from Base64
        csv_bytes = base64.b64decode(report_bytes_elem[0].text)
        csv_text = csv_bytes.decode("utf-8")

        # Load CSV into DataFrame
        return pd.read_csv(StringIO(csv_text))