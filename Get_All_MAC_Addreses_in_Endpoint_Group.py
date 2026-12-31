
import requests
import pandas as pd
import urllib3
from getpass import getpass
from pathlib import Path

# ==========================================
# CISCO ISE CONFIGURATION
# ==========================================

ISE_HOST = "1.1.1.1"
ISE_PORT = 9060
BASE_URL = f"https://{ISE_HOST}:{ISE_PORT}/ers/config"

urllib3.disable_warnings(
    urllib3.exceptions.InsecureRequestWarning
)

# ==========================================
# USER INPUT
# ==========================================

print("=" * 55)
print("Cisco ISE - MAC Address Export Tool")
print("=" * 55)

GROUP_NAME = input(
    "Enter Endpoint Identity Group name: "
).strip()

if not GROUP_NAME:
    raise SystemExit("ERROR: Group name cannot be empty.")

USERNAME = input("Enter ISE username: ").strip()
PASSWORD = getpass("Enter ISE password: ")

OUTPUT_FILE = Path(f"{GROUP_NAME}_MAC_Addresses.xlsx")

# ==========================================
# API SESSION
# ==========================================

session = requests.Session()
session.auth = (USERNAME, PASSWORD)
session.verify = False
session.trust_env = False

session.headers.update({
    "Accept": "application/json",
    "Content-Type": "application/json"
})


# ==========================================
# FIND ENDPOINT GROUP ID
# ==========================================

def get_group_id(group_name):

    print(f"\nSearching for group: {group_name}")

    response = session.get(
        f"{BASE_URL}/endpointgroup",
        params={
            "filter": f"name.EQ.{group_name}"
        },
        timeout=60
    )

    response.raise_for_status()

    groups = response.json()["SearchResult"].get(
        "resources", []
    )

    for group in groups:

        if group["name"] == group_name:

            print(f"Group found: {group['name']}")
            print(f"Group ID: {group['id']}")

            return group["id"]

    raise ValueError(
        f"Endpoint Identity Group '{group_name}' not found."
    )


# ==========================================
# RETRIEVE ENDPOINT DESCRIPTION
# ==========================================

def get_endpoint_description(endpoint_id):

    response = session.get(
        f"{BASE_URL}/endpoint/{endpoint_id}",
        timeout=60
    )

    response.raise_for_status()

    endpoint = response.json()["ERSEndPoint"]

    return endpoint.get("description") or ""


# ==========================================
# RETRIEVE ALL MAC ADDRESSES
# ==========================================

def get_mac_addresses(group_id):

    mac_addresses = []
    page = 1

    while True:

        print(f"\nRetrieving endpoints - page {page}")

        response = session.get(
            f"{BASE_URL}/endpoint",
            params={
                "filter": f"groupId.EQ.{group_id}",
                "size": 100,
                "page": page
            },
            timeout=60
        )

        response.raise_for_status()

        results = response.json()["SearchResult"]
        endpoints = results.get("resources", [])
        total = results.get("total", 0)

        for endpoint in endpoints:

            endpoint_id = endpoint["id"]
            mac_address = endpoint["name"]

            # Retrieve endpoint description
            description = get_endpoint_description(
                endpoint_id
            )

            mac_addresses.append({
                "MAC Address": mac_address,
                "Description": description,
                "Endpoint Group": GROUP_NAME,
                "Endpoint ID": endpoint_id
            })

            print(
                f"[{len(mac_addresses)}/{total}] "
                f"{mac_address} - {description}"
            )

        if not results.get("nextPage"):
            break

        page += 1

    return mac_addresses


# ==========================================
# EXPORT TO EXCEL
# ==========================================

def export_to_excel(mac_addresses):

    df = pd.DataFrame(
        mac_addresses,
        columns=[
            "MAC Address",
            "Description",
            "Endpoint Group",
            "Endpoint ID"
        ]
    )

    # Remove duplicate MAC addresses
    df = df.drop_duplicates(subset=["MAC Address"])

    # Sort MAC addresses alphabetically
    df = df.sort_values("MAC Address")

    with pd.ExcelWriter(
        OUTPUT_FILE,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            sheet_name="MAC Addresses",
            index=False
        )

        worksheet = writer.sheets["MAC Addresses"]

        # Configure column widths
        worksheet.column_dimensions["A"].width = 23
        worksheet.column_dimensions["B"].width = 65
        worksheet.column_dimensions["C"].width = 30
        worksheet.column_dimensions["D"].width = 42

        # Store values as literal text, not formulas
        for row in worksheet.iter_rows(min_row=2):
            for cell in row:
                if isinstance(cell.value, str):
                    cell.data_type = "s"

        # Enable Excel filters
        worksheet.auto_filter.ref = worksheet.dimensions

        # Freeze header row
        worksheet.freeze_panes = "A2"

    print("\n" + "=" * 55)
    print("EXPORT COMPLETED SUCCESSFULLY")
    print("=" * 55)
    print(f"ISE Server: {ISE_HOST}")
    print(f"Endpoint Group: {GROUP_NAME}")
    print(f"Total unique MAC addresses: {len(df)}")
    print(f"Excel file: {OUTPUT_FILE.resolve()}")
    print("=" * 55)


# ==========================================
# MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    try:

        group_id = get_group_id(GROUP_NAME)

        mac_addresses = get_mac_addresses(group_id)

        export_to_excel(mac_addresses)

    except requests.exceptions.HTTPError as error:

        status_code = error.response.status_code

        if status_code == 401:
            print("\nERROR: Invalid username or password.")

        elif status_code == 403:
            print("\nERROR: Insufficient ERS API permissions.")

        elif status_code == 404:
            print("\nERROR: API resource not found.")

        else:
            print(f"\nHTTP ERROR: {error}")

    except requests.exceptions.Timeout:
        print("\nERROR: Cisco ISE API request timed out.")

    except requests.exceptions.ConnectionError as error:
        print(f"\nERROR: Unable to connect to {ISE_HOST}.")
        print(f"API URL: {BASE_URL}")
        print(f"Detailed error: {error}")

    except PermissionError:
        print("\nERROR: Unable to save the Excel file.")
        print("Check whether the spreadsheet is already open.")

    except (requests.exceptions.RequestException,
            ValueError, KeyError, OSError) as error:

        print(f"\nERROR: {error}")

    except KeyboardInterrupt:
        print("\nOperation cancelled by user.")

    finally:
        session.close()
