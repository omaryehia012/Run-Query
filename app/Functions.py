from datetime import datetime
import pandas as pd
from fastapi import FastAPI, Query, HTTPException, Depends, status, Security
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from typing import Optional
from datetime import datetime, timedelta
import requests
import base64
from io import StringIO
import csv
import math
import os
from collections import defaultdict
from lxml import etree as ET
from dateutil.parser import parse as parse_date
import json
from typing import Any, Dict, List, Union


# === Functions ===
# === Grouping Function =====

def hierarchical_group_with_totals(
    data,
    level1_group: str,
    level2_group: str,
    value_fields: Optional[list] = None,  # ✅ Now optional
    percent_fields: Optional[dict] = None,
    variance_percent_fields: Optional[dict] = None,
    avg_fields: Optional[list] = None
):
    """
    Generic hierarchical grouping with support for optional value aggregation,
    percent recalculation, variance %, and average calculation.

    Args:
        data (list[dict]): Input data rows.
        level1_group (str): Top-level group key.
        level2_group (str): Second-level group key.
        value_fields (list[str], optional): Fields to aggregate (numeric).
        percent_fields (dict, optional): { percent_field: (numerator, denominator) }.
        variance_percent_fields (dict, optional): { variance_field: (current, baseline) }.
        avg_fields (list[str], optional): Fields to calculate average for.

    Returns:
        dict: Nested result with recalculated fields and totals.
    """
    level1_map = defaultdict(list)
    for row in data:
        level1_key = row.get(level1_group)
        level1_map[level1_key].append(row)

    data1 = []
    grand_totals = defaultdict(float)
    grand_counts = defaultdict(int)

    for level1_key, rows in level1_map.items():
        group_total = defaultdict(float)
        group_counts = defaultdict(int)
        data2 = []

        for row in rows:
            item = {k: row[k] for k in row if k != level1_group}
            data2.append(item)

            if value_fields:
                for field in value_fields:
                    value = row.get(field)
                    try:
                        value = float(value)
                    except (ValueError, TypeError):
                        value = 0
                    group_total[field] += value

            if avg_fields:
                for field in avg_fields:
                    value = row.get(field)
                    try:
                        value = float(value)
                        group_total[f"{field}"] += value
                        group_counts[f"{field}"] += 1
                    except (ValueError, TypeError):
                        pass

        # Recalculate percent fields for group
        if percent_fields:
            for percent_field, (num_field, denom_field) in percent_fields.items():
                numerator = group_total.get(num_field, 0)
                denominator = group_total.get(denom_field, 0)
                group_total[percent_field] = round((numerator / denominator * 100), 2) if denominator else 0.0

        # Variance percent fields with formatted %
        if variance_percent_fields:
            for percent_field, (num_field, denom_field) in variance_percent_fields.items():
                numerator = group_total.get(num_field, 0)
                denominator = group_total.get(denom_field, 0)
                if denominator:
                    variance = round((numerator - denominator) / denominator * 100, 2)
                    group_total[percent_field] = f"{variance} %"
                else:
                    group_total[percent_field] = None

        # Compute averages for group
        if avg_fields:
            for field in avg_fields:
                total = group_total.get(f"{field}", 0)
                count = group_counts.get(f"{field}", 0)
                group_total[f"{field}"] = round(total / count, 2) if count else 0.0
                grand_totals[f"{field}"] += total
                grand_counts[f"{field}"] += count

        if value_fields:
            for field in value_fields:
                grand_totals[field] += group_total[field]

        entry = {
            level1_group: level1_key,
            **group_total,
            "subList": True,
            "hasFooter": True,
            "data2": data2
        }
        data1.append(entry)

    # Grand total percent recalculation
    if percent_fields:
        for percent_field, (num_field, denom_field) in percent_fields.items():
            numerator = grand_totals.get(num_field, 0)
            denominator = grand_totals.get(denom_field, 0)
            grand_totals[percent_field] = round((numerator / denominator * 100), 2) if denominator else 0.0

    if variance_percent_fields:
        for percent_field, (num_field, denom_field) in variance_percent_fields.items():
            numerator = grand_totals.get(num_field, 0)
            denominator = grand_totals.get(denom_field, 0)
            if denominator:
                variance = round((numerator - denominator) / denominator * 100, 2)
                grand_totals[percent_field] = f"{variance} %"
            else:
                grand_totals[percent_field] = None

    if avg_fields:
        for field in avg_fields:
            total = grand_totals.get(f"{field}", 0)
            count = grand_counts.get(f"{field}", 0)
            grand_totals[f"{field}"] = round(total / count, 2) if count else 0.0

    final = {
        **grand_totals,
        "subList": True,
        "hasFooter": True,
        "data1": data1
    }

    return final



def escape_sql(value: str) -> str:
    """Escape single quotes for safe SQL string use."""
    return value.replace("'", "''") if value else value

def build_optional_filter(column_name: str, value: str) -> str:
    """Return SQL LIKE filter or empty string if value is None."""
    if value:
        value = escape_sql(value)
        return f"UPPER({column_name}) LIKE UPPER('%{value}%')"
    return ""


# === SQL Query Functions ===
def read_sql_file(file_path: str) -> str:
    """
    Read SQL query from file.
    
    Args:
        file_path (str): Path to the SQL file
        
    Returns:
        str: SQL query content
    """
    full_path = os.path.join("app/queries/sql_files", file_path)
    
    if not os.path.exists(full_path):
        raise FileNotFoundError(f"SQL file not found: {full_path}")
    
    with open(full_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Extract SQL part (remove comments)
    lines = content.split('\n')
    sql_lines = []
    
    for line in lines:
        line = line.strip()
        if line and not line.startswith('--'):
            sql_lines.append(line)
    
    return '\n'.join(sql_lines)


def format_or_default(date_str: str, default_val: str = "") -> str:
    """
    Format date string to YYYY-MM-DD format for SQL queries.
    
    Args:
        date_str (str): Date string in various formats
        default_val (str): Default value if date_str is empty
        
    Returns:
        str: Date in YYYY-MM-DD format
    """
    try:
        if not date_str:
            return default_val
        
        # Try to parse the date string
        from datetime import datetime
        
        # Try different date formats
        date_formats = [
            "%Y-%m-%d",      # 2024-01-01
            "%d-%m-%Y",      # 01-01-2024
            "%m/%d/%Y",      # 01/01/2024
            "%Y/%m/%d",      # 2024/01/01
            "%d/%m/%Y",      # 01/01/2024
        ]
        
        for fmt in date_formats:
            try:
                parsed_date = datetime.strptime(date_str, fmt)
                return parsed_date.strftime("%Y-%m-%d")
            except ValueError:
                continue
        
        # If none of the formats work, raise an error
        raise ValueError(f"Unable to parse date: {date_str}")
        
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid date format: {date_str}. Accepted formats: YYYY-MM-DD, DD-MM-YYYY, MM/DD/YYYY, etc. Error: {str(e)}"
        )
    
def is_number(value: Any) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False

def format_number(value: Any) -> str:
    try:
        val = float(value)
        if val.is_integer():
            return f"{int(val):,}"
        return f"{val:,.2f}"
    except Exception:
        return str(value)

def build_tree_parent_details_child(second_list: List[Dict[str, Any]], colspan: int, has_footer: bool) -> str:
    """Render nested detail rows with optional footer totals."""
    p = [f"<tr class='detail-row'><td colspan='{colspan}'>",
         "<table><thead><tr>"]

    # Headers
    if second_list:
        keys = [k for k in second_list[0].keys() if not isinstance(second_list[0][k], (list, dict))]
        for key in keys:
            p.append(f"<th>{key}</th>")
        p.append("</tr></thead><tbody>")

        # Rows
        totals = {k: 0 for k in keys}
        for i, element in enumerate(second_list, start=1):
            bg_color = "#ffffff" if i % 2 == 0 else "#fefefe17"
            p.append(f"<tr style='background-color:{bg_color};color:black'>")
            for key in keys:
                val = element.get(key, "")
                if is_number(val):
                    totals[key] += float(val)
                    value = format_number(val)
                else:
                    value = val or ""
                p.append(f"<td>{value}</td>")
            p.append("</tr>")

        # Footer totals
        if has_footer:
            p.append("<tr style='background-color:#e9ecef;font-weight:bold'>")
            for key in keys:
                if is_number(totals[key]):
                    p.append(f"<td>{format_number(totals[key])}</td>")
                else:
                    p.append("<td>Total</td>")
            p.append("</tr>")

        p.append("</tbody></table></td></tr>")
    return "".join(p)


def build_tree_parent_master_details(root: Dict[str, Any]) -> str:
    """Render master-detail JSON into expandable HTML with footers."""
    html = ["<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><style>"]
    html.append("""
        body { font-family: sans-serif; background-color: #f8f9fa; margin: 20px; }
        table { width: 100%; border-collapse: collapse; background-color: #fff; box-shadow: 0 2px 5px rgba(0,0,0,0.05);}
        th { background-color: #e9ecef; color: #333; text-align: left; padding: 10px; }
        td { padding: 10px; border: 1px solid #dee2e6; }
        tbody tr.master-row:nth-child(odd) { background-color: #f8f9fc; }
        tbody tr.master-row:nth-child(even) { background-color: #ffffff; }
        .detail-row { display: none; background-color: #f1f3f5; }
        .detail-row td { padding: 0; }
        .detail-row table { width: 100%; border-collapse: collapse; background-color: #f1f3f5; }
        .detail-row th, .detail-row td { padding: 8px; border: 1px solid #dee2e6; }
        .toggle-arrow { cursor: pointer; font-weight: bold; user-select: none; display: inline-block; padding: 0 5px; }
        .arrow-cell { width: 40px; text-align: center; }
    """)
    html.append("</style></head><body>")

    # detect first array
    first_list = None
    for k, v in root.items():
        if isinstance(v, list):
            first_list = v
            break
    if not first_list:
        return "<p>No list found in JSON</p>"

    # Build master table
    html.append("<table id='masterTable'><thead><tr><th></th>")
    first_row = first_list[0]
    master_keys = [k for k in first_row.keys() if k not in ("subList", "hasFooter") and not isinstance(first_row[k], (list, dict))]
    for key in master_keys:
        html.append(f"<th>{key}</th>")
    html.append("</tr></thead><tbody>")

    grand_totals = {k: 0 for k in master_keys if "Total" in k}

    for element in first_list:
        html.append("<tr class='master-row'><td class='arrow-cell'><span class='toggle-arrow'>▶</span></td>")
        child_list, has_footer = None, False
        for key, val in element.items():
            if key in ("subList", "hasFooter"):
                if key == "hasFooter":
                    has_footer = bool(val)
                continue
            if not isinstance(val, (list, dict)):
                if key in grand_totals and is_number(val):
                    grand_totals[key] += float(val)
                value = format_number(val) if is_number(val) else (val or "")
                html.append(f"<td>{value}</td>")
            elif isinstance(val, list):
                child_list = val
        html.append("</tr>")
        if child_list:
            html.append(build_tree_parent_details_child(child_list, len(master_keys) + 1, has_footer))

    # grand total row
    html.append("<tr style='background-color:#dfe6e9;font-weight:bold'>")
    html.append(f"<td colspan='{len(master_keys)-len(grand_totals)+1}'>Grand Total</td>")
    for k in master_keys:
        if k in grand_totals:
            html.append(f"<td>{format_number(grand_totals[k])}</td>")
        else:
            html.append("<td></td>")
    html.append("</tr>")

    html.append("</tbody></table>")

    # JS
    html.append("""
    <script>
    const arrows = document.querySelectorAll('.toggle-arrow');
    const detailRows = document.querySelectorAll('.detail-row');
    arrows.forEach((arrow, index) => {
        arrow.addEventListener('click', () => {
            const detailRow = detailRows[index];
            const isVisible = detailRow.style.display === 'table-row';
            detailRows.forEach((row, i) => {
                row.style.display = 'none';
                arrows[i].textContent = '▶';
            });
            if (!isVisible) {
                detailRow.style.display = 'table-row';
                arrow.textContent = '▼';
            }
        });
    });
    </script>
    """)
    html.append("</body></html>")
    return "".join(html)

def escape_sql(value: str) -> str:
    return value.replace("'", "''") if value else ""

def sanitize_for_json(value):
            if isinstance(value, float):
                if math.isinf(value) or math.isnan(value):
                    return None
            if isinstance(value, dict):
                return {k: sanitize_for_json(v) for k, v in value.items()}
            if isinstance(value, list):
                return [sanitize_for_json(v) for v in value]
            return value

def safe_value(val):
    try:
        f = float(val)
        if math.isinf(f) or math.isnan(f):
            return None
        return f if '.' in val else int(f)
    except:
        return val or None
    
def safe_parse_date(value):
    """Safely parse date values from Fusion/DB."""
    if not value or str(value).strip().lower() in ["none", "null", ""]:
        return ""
    try:
        return parse_date(str(value)).strftime("%Y-%m-%d")
    except Exception:
        return str(value)  # fallback: keep as-is


def round_numeric_fields(obj, decimals=2):
    """
    Recursively round all numeric values in nested dict/list structures.
    """
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (int, float)):
                obj[k] = round(v, decimals)
            else:
                round_numeric_fields(v, decimals)
    elif isinstance(obj, list):
        for item in obj:
            round_numeric_fields(item, decimals)
    return obj



def normalize_date(input_date: str, is_start: bool = True) -> str:
    """
    Normalize user-supplied date into YYYY-MM-DD.
    Supports:
    - YYYY-MM-DD
    - DD-MM-YYYY
    - MM-YY → first/last day of that month
    - MM → first/last day of that month in current year
    """
    if not input_date:
        return None

    formats = ["%Y-%m-%d", "%d-%m-%Y"]
    for fmt in formats:
        try:
            return datetime.strptime(input_date, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue

    # MM-YY (month-year)
    try:
        parsed = datetime.strptime(input_date, "%m-%y")
        if is_start:
            return parsed.replace(day=1).strftime("%Y-%m-%d")
        else:
            # end of month
            next_month = parsed.replace(day=28) + timedelta(days=4)
            end_of_month = next_month - timedelta(days=next_month.day)
            return end_of_month.strftime("%Y-%m-%d")
    except ValueError:
        pass

    # MM (month only, current year)
    try:
        month = int(input_date)
        today = date.today()
        parsed = date(today.year, month, 1)
        if is_start:
            return parsed.strftime("%Y-%m-%d")
        else:
            # end of month
            next_month = parsed.replace(day=28) + timedelta(days=4)
            end_of_month = next_month - timedelta(days=next_month.day)
            return end_of_month.strftime("%Y-%m-%d")
    except Exception:
        pass

    raise HTTPException(status_code=400, detail=f"Invalid date format: {input_date}")