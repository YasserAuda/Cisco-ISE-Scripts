
import requests
import getpass
import csv
import urllib3
from collections import defaultdict
from tabulate import tabulate

ISE_IP = "1.1.1.1"
BASE_URL = f"https://{ISE_IP}:9060/ers/config/networkdevice"

# Set to True if your ISE certificate is trusted
VERIFY_SSL = False

if not VERIFY_SSL:
    urllib3.disable_warnings(
        urllib3.exceptions.InsecureRequestWarning
    )

username = input("ISE Username: ")
password = getpass.getpass("ISE Password: ")

session = requests.Session()
session.auth = (username, password)
session.verify = VERIFY_SSL
session.headers.update({
    "Accept": "application/json"
})


def get_json(url, params=None):
    response = session.get(
        url, params=params, timeout=30
    )
    response.raise_for_status()
    return response.json()


def get_devices():
    devices = []
    page = 1

    while True:
        data = get_json(
            BASE_URL,
            params={"size": 100, "page": page}
        )

        result = data.get("SearchResult", {})
        resources = result.get("resources", [])

        if not resources:
            break

        devices.extend(resources)

        print(f"Retrieved {len(devices)} devices...")

        if not result.get("nextPage"):
            break

        page += 1

    return devices


def get_device_details(device_id):
    data = get_json(f"{BASE_URL}/{device_id}")
    device = data.get("NetworkDevice", {})

    location = "Unknown"
    device_type = "Unknown"

    for group in device.get("NetworkDeviceGroupList", []):
        if group.startswith("Location#"):
            location = group.split("#")[-1]

        elif group.startswith("Device Type#"):
            device_type = group.split("#")[-1]

    model = device.get("modelName") or device_type

    ip_addresses = []

    for ip in device.get("NetworkDeviceIPList", []):
        address = ip.get("ipaddress", "")
        mask = ip.get("mask")

        if mask is not None:
            address = f"{address}/{mask}"

        ip_addresses.append(address)

    return {
        "Name": device.get("name", "Unknown"),
        "IP Address": ", ".join(ip_addresses),
        "Location": location,
        "Model": model,
        "Device Type": device_type
    }


def display_devices(devices):
    if not devices:
        print("\nNo matching devices found.")
        return

    devices = sorted(
        devices, key=lambda x: x["Name"].lower()
    )

    print(tabulate(
        devices,
        headers="keys",
        tablefmt="simple"
    ))

    print(f"\nTotal devices: {len(devices)}")


def group_devices(devices, field):
    groups = defaultdict(list)

    for device in devices:
        groups[device[field]].append(device)

    for group in sorted(groups):
        print("\n" + "=" * 80)
        print(f"{field}: {group}")
        print(f"Device count: {len(groups[group])}")
        print("=" * 80)

        display_devices(groups[group])


def search_devices(devices, field):
    keyword = input(
        f"Enter {field.lower()} to search: "
    ).strip().lower()

    results = [
        device for device in devices
        if keyword in device[field].lower()
    ]

    display_devices(results)


def export_csv(devices):
    filename = "ise_network_devices.csv"

    fields = [
        "Name",
        "IP Address",
        "Location",
        "Model",
        "Device Type"
    ]

    with open(filename, "w", newline="",
              encoding="utf-8-sig") as file:

        writer = csv.DictWriter(
            file, fieldnames=fields
        )

        writer.writeheader()
        writer.writerows(devices)

    print(f"\nExported {len(devices)} devices to {filename}")


def main():
    print(f"\nConnecting to Cisco ISE: {ISE_IP}")

    try:
        resources = get_devices()
        devices = []

        total = len(resources)

        print(f"\nFound {total} network devices.")

        for index, resource in enumerate(resources, 1):
            print(
                f"\rRetrieving details: {index}/{total}",
                end="",
                flush=True
            )

            devices.append(
                get_device_details(resource["id"])
            )

        print("\n\nDevice retrieval complete.")

        while True:
            print("\n" + "=" * 50)
            print("CISCO ISE NETWORK DEVICE INVENTORY")
            print("=" * 50)
            print("1. Display all network devices")
            print("2. Group devices by location")
            print("3. Group devices by model")
            print("4. Search by location")
            print("5. Search by model")
            print("6. Export all devices to CSV")
            print("7. Exit")

            choice = input("\nSelect an option: ")

            if choice == "1":
                display_devices(devices)

            elif choice == "2":
                group_devices(devices, "Location")

            elif choice == "3":
                group_devices(devices, "Model")

            elif choice == "4":
                search_devices(devices, "Location")

            elif choice == "5":
                search_devices(devices, "Model")

            elif choice == "6":
                export_csv(devices)

            elif choice == "7":
                print("Exiting...")
                break

            else:
                print("Invalid option.")

    except requests.exceptions.HTTPError as error:
        status = error.response.status_code

        if status == 401:
            print("\nAuthentication failed.")

        elif status == 403:
            print("\nInsufficient ERS API permissions.")

        else:
            print(f"\nHTTP error: {error}")

    except requests.exceptions.RequestException as error:
        print(f"\nConnection error: {error}")

    finally:
        session.close()


if __name__ == "__main__":
    main()
