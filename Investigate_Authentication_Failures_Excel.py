"""Show failed authentication details and ISE diagnostic mappings.
Read-only Cisco ISE API utility. Run from a trusted management network.
"""

import re
import sys
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from getpass import getpass
from urllib.parse import quote

import requests
import urllib3

ISE_HOST = "1.1.1.1"
ERS_PORT = 9060
MNT_PORT = 443
ERS_URL = f"https://{ISE_HOST}:{ERS_PORT}/ers/config"
MNT_URL = f"https://{ISE_HOST}:{MNT_PORT}/admin/API/mnt"
TIMEOUT = (10, 120)

# As requested: bypass certificate verification and suppress its warning.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def connect():
    username = required("Enter ISE username: ")
    password = getpass("Enter ISE password: ")
    if not password:
        raise ValueError("Password cannot be empty.")
    session = requests.Session()
    session.auth = (username, password)
    session.verify = False
    session.trust_env = False  # Direct connection; ignore system proxy settings.
    return session


def required(prompt):
    value = input(prompt).strip()
    if not value:
        raise ValueError("Input cannot be empty.")
    return value


def get(session, url, accept, params=None):
    # No redirect: keep Basic authentication on the intended API server.
    response = session.get(url, headers={"Accept": accept}, params=params,
                           timeout=TIMEOUT, allow_redirects=False)
    response.raise_for_status()
    if 300 <= response.status_code < 400:
        raise ValueError(f"Unexpected redirect from {url}. Check node and port.")
    return response


def normalize_mac(value):
    value = str(value or "").strip()
    if not re.fullmatch(r"[0-9A-Fa-f:.\-]+", value):
        raise ValueError("Enter a valid 12-digit MAC address.")
    digits = re.sub(r"[:.\-]", "", value).upper()
    if not re.fullmatch(r"[0-9A-F]{12}", digits):
        raise ValueError("Enter a valid 12-digit MAC address.")
    return ":".join(digits[i:i+2] for i in range(0, 12, 2))


def maybe_mac(value):
    try:
        return normalize_mac(value)
    except ValueError:
        return ""


def show(rows):
    if not rows:
        print("\nNo matching records returned.")
        return
    for i, row in enumerate(rows, 1):
        print(f"\n--- Record {i} of {len(rows)} ---")
        for label, value in row.items():
            print(f"{label}: {value if value not in (None, '') else '(not returned)'}")


def run(main):
    try:
        main()
    except KeyboardInterrupt:
        print("\nOperation cancelled.")
        return 130
    except requests.HTTPError as error:
        code = error.response.status_code
        explanation = {
            401: "Authentication rejected; check ISE credentials.",
            403: "Access denied; check ERS or MnT API permissions.",
            404: "Resource or API not found; check ISE node, port and version.",
            429: "API rate limit reached; retry later."
        }.get(code, "ISE rejected the request.")
        print(f"\nHTTP {code}: {explanation}", file=sys.stderr)
        print(f"URL: {error.request.url}", file=sys.stderr)
        return 1
    except (requests.RequestException, ValueError, KeyError, OSError) as error:
        print(f"\nERROR: {error}", file=sys.stderr)
        print("Check connectivity, API settings, permissions and node role.",
              file=sys.stderr)
        return 1
    except ImportError as error:
        print(f"\nMissing dependency: {error}. Install required packages with: python -m pip install requests urllib3 openpyxl",
              file=sys.stderr)
        return 1
    return 0

from ipaddress import ip_address
from xml.etree import ElementTree as ET


def tag(element):
    return element.tag.rsplit("}", 1)[-1]


def mnt_xml(session, resource):
    response = get(session, f"{MNT_URL}/{resource}", "application/xml")
    # Refuse DTDs/entities and unexpected HTML/error bodies.
    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)", response.content, re.I):
        raise ValueError("Unsafe XML document rejected.")
    try:
        root = ET.fromstring(response.content)
    except ET.ParseError as error:
        raise ValueError("MnT returned malformed or non-XML data.") from error
    if tag(root).casefold() in ("html", "error", "errors", "errorresponse"):
        raise ValueError(f"MnT returned {tag(root)} instead of session data.")
    return root


def values(element, *names):
    allowed = set(names)
    results = []
    for child in element:
        if tag(child) in allowed:
            text = " ".join(t.strip() for t in child.itertext() if t.strip())
            if text:
                results.append(text)
    return "; ".join(results)


def session_row(element):
    # Explicit allowlist: never print raw XML or RADIUS/custom attributes.
    return {
        "MAC Address": values(element, "calling_station_id", "end_point_mac_address", "mac_address"),
        "Username": values(element, "user_name", "username"),
        "Endpoint IP": values(element, "framed_ip_address", "framed_ipv6_address", "endpoint_ip_address"),
        "Network Device": values(element, "network_device_name", "nas_identifier"),
        "NAS IP": values(element, "nas_ip_address", "nas_ipv6_address"),
        "Port": values(element, "nas_port_id", "nas_port"),
        "ISE Node": values(element, "acs_server", "server"),
        "Authentication Method": values(element, "authentication_method", "auth_method"),
        "Authentication Protocol": values(element, "authen_protocol", "auth_protocol", "eap_authentication"),
        "Identity Group": values(element, "identity_group"),
        "Authorization Profile": values(element, "selected_azn_profiles"),
        "Session ID": values(element, "audit_session_id", "acct_session_id"),
        "Authentication Time": values(element, "auth_acs_timestamp", "acs_timestamp"),
        "Posture Status": values(element, "posture_status"),
    }


def active_list(session):
    print("Retrieving active sessions from MnT; this may take a moment...")
    root = mnt_xml(session, "Session/ActiveList")
    if tag(root) != "activeSessionList":
        raise ValueError(f"Unexpected active-session response: {tag(root)}.")
    records = [session_row(e) for e in root.iter() if tag(e) == "activeSession"]
    total = root.attrib.get("noOfActiveSession")
    if total is not None and int(total) != len(records):
        raise ValueError("ActiveList count differs from returned records; refusing incomplete results.")
    if len(records) >= 250000:
        print("WARNING: ActiveList may be capped at 250,000 sessions.")
    print(f"MnT returned {len(records)} active session records.")
    return records


def ip_matches(value, target):
    if not value:
        return False
    for token in re.split(r"[;\s,]+", value):
        try:
            if ip_address(token) == target:
                return True
        except ValueError:
            pass
    return False


def session_details(session, resource):
    try:
        root = mnt_xml(session, resource)
    except requests.HTTPError as error:
        if error.response.status_code == 404:
            print("No record returned (HTTP 404); check MnT availability if unexpected.")
            return []
        raise
    if tag(root) not in ("sessionParameters", "activeSessionList", "activeSession"):
        raise ValueError(f"Unexpected session-detail response: {tag(root)}.")
    return [session_row(e) for e in root.iter()
            if tag(e) in ("sessionParameters", "activeSession") and len(e)]


def integer_input(prompt, default, low, high):
    value = input(prompt).strip()
    number = int(value) if value else default
    if not low <= number <= high:
        raise ValueError(f"Enter a value between {low} and {high}.")
    return number


def history_options():
    mac = normalize_mac(required("Enter MAC address: "))
    hours = integer_input("Lookback hours [24, maximum 240]: ", 24, 1, 240)
    limit = integer_input("Maximum records [100, maximum 500]: ", 100, 1, 500)
    return mac, hours, limit


def auth_history(session, mac, hours, limit):
    root = mnt_xml(session, f"AuthStatus/MACAddress/{quote(mac, safe=':')}/{hours*3600}/{limit}/All")
    if tag(root) != "authStatusOutputList":
        raise ValueError(f"Unexpected authentication response: {tag(root)}.")
    rows = []
    for batch in root.iter():
        if tag(batch) != "authStatusList":
            continue
        for record in batch:
            if tag(record) != "authStatusElements":
                continue
            row = session_row(record)
            row["MAC Address"] = row["MAC Address"] or batch.get("key", mac)
            passed = values(record, "passed").lower() in ("true", "1")
            failed = values(record, "failed").lower() in ("true", "1")
            row = {
                "Result": "Failed" if failed and not passed else
                          "Passed" if passed and not failed else "Unknown",
                "Timestamp": values(record, "acs_timestamp", "auth_acs_timestamp"),
                **row,
                "Failure Reason": values(record, "failure_reason"),
                "Message Code": values(record, "message_code"),
                "Execution Step Codes": values(record, "execution_steps"),
                "Identity Store": values(record, "identity_store", "authentication_identity_store"),
                "Matched Authentication Rule": values(record, "identity_policy_matched_rule"),
                "Matched Authorization Rule": values(record, "authorization_policy_matched_rule"),
            }
            rows.append(row)
    if len(rows) >= limit:
        print("WARNING: Requested record limit reached; older events may be omitted.")
    return rows

def failure_map(session):
    try:
        root = mnt_xml(session, "FailureReasons")
    except requests.HTTPError as error:
        if error.response.status_code not in (403, 404):
            raise
        print("WARNING: Failure reason catalog unavailable; showing event diagnostics.")
        return {}
    if tag(root) != "failureReasonList":
        raise ValueError(f"Unexpected failure reason catalog: {tag(root)}.")
    return {e.get("id"): {
        "Mapped Code": values(e, "code"),
        "Possible Cause (ISE)": values(e, "cause"),
        "Suggested Resolution (ISE)": values(e, "resolution")
    } for e in root.iter() if tag(e) == "failureReason" and e.get("id")}


def save_excel(rows, mac, hours, limit, events):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Failed Authentications"
    headers = list(dict.fromkeys([
        "Result", "Timestamp", *session_row(ET.Element("empty")).keys(),
        "Failure Reason", "Message Code", "Execution Step Codes",
        "Identity Store", "Matched Authentication Rule",
        "Matched Authorization Rule", "Mapped Code", "Possible Cause (ISE)",
        "Suggested Resolution (ISE)", "Diagnostic Mapping",
        *(key for row in rows for key in row)
    ]))
    sheet.append(headers)
    for row in rows:
        sheet.append([str(row.get(key) or "") for key in headers])
        # Treat API data as literal text, never as Excel formulas.
        for cell in sheet[sheet.max_row]:
            cell.data_type = "s"
    summary = workbook.create_sheet("Summary")
    for record in [
        ("Metric", "Value"), ("MAC Address", mac),
        ("Lookback hours", hours), ("Requested record limit", limit),
        ("Returned events", len(events)), ("Failed events", len(rows)),
        ("Unknown events", sum(r["Result"] == "Unknown" for r in events)),
        ("Record limit reached", "Yes" if len(events) >= limit else "No"),
        ("Exported at (local time)", datetime.now().isoformat(timespec="seconds")),
    ]:
        summary.append(record)
    for ws in workbook:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="17365D")
        for column in ws.columns:
            width = min(65, max(14, max(len(str(c.value or "")) for c in column) + 2))
            ws.column_dimensions[get_column_letter(column[0].column)].width = width
            for cell in column[1:]:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    filename = f"Authentication_Failures_{mac.replace(':', '')}_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:8]}.xlsx"
    path = Path(__file__).resolve().parent / filename
    workbook.save(path)
    print(f"\nExcel report saved: {path}")
    return path


def main():
    print("Cisco ISE - Authentication Failure Investigation")
    mac, hours, limit = history_options()
    with connect() as session:
        events = auth_history(session, mac, hours, limit)
        failures = [row for row in events if row["Result"] == "Failed"]
        print(f"\nFailed events: {len(failures)} of {len(events)} returned records.")
        if failures:
            catalog = failure_map(session)
            for row in failures:
                candidates = [
                    re.match(r"\s*(\d+)\b", str(row["Failure Reason"])),
                    re.match(r"\s*(\d+)\b", str(row["Message Code"]))
                ]
                mapped = next((catalog[m.group(1)] for m in candidates
                               if m and m.group(1) in catalog), None)
                if mapped:
                    row.update(mapped)
                else:
                    row["Diagnostic Mapping"] = "No matching catalog entry; inspect ISE Live Logs."
        show(failures)
        if any(r["Result"] == "Unknown" for r in events):
            print("WARNING: Some returned events lack a definitive pass/fail status.")
        print("For detailed per-step traces, use the corresponding authentication in ISE Live Logs.")
        save_excel(failures, mac, hours, limit, events)

if __name__ == "__main__":
    raise SystemExit(run(main))
