"""Read-only Cisco ISE authorization profile attribute viewer."""

import requests
import urllib3
from getpass import getpass
from urllib.parse import quote

ISE_HOST = "1.1.1.1"
ISE_PORT = 9060
BASE_URL = f"https://{ISE_HOST}:{ISE_PORT}/ers/config"

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def display_attributes(profile):
    attributes = profile.get("advancedAttributes") or []
    if not attributes:
        print("No advanced attributes returned.")
        return

    for index, attribute in enumerate(attributes, 1):
        lhs = attribute.get("leftHandSideDictionaryAttribue") or {}
        rhs = attribute.get("rightHandSideAttribueValue")
        if rhs is None:
            rhs = attribute.get("rightHandSideAttributeValue")

        dictionary = lhs.get("dictionaryName", "")
        name = lhs.get("attributeName", "")
        label = ":".join(part for part in (dictionary, name) if part)

        print(f"\nAttribute {index}: {label or '(unnamed)'}")
        if isinstance(rhs, dict):
            value = rhs.get("value")
            if value is not None:
                print(f"Value: {value}")
            elif rhs.get("attributeName"):
                print("Value: (dictionary reference) "
                      f"{rhs.get('dictionaryName', '')}:{rhs['attributeName']}")
            else:
                print("Value: (not returned by ISE)")
        elif isinstance(rhs, str):
            print(f"Value: {rhs}")
        else:
            print("Value: (not returned by ISE)")


def main():
    print("=" * 55)
    print("Cisco ISE - iPSK Authorization Profile Checker")
    print("=" * 55)

    profile_name = input("Enter Authorization Profile name: ").strip()
    if not profile_name:
        raise ValueError("Authorization Profile name cannot be empty.")
    username = input("Enter ISE username: ").strip()
    password = getpass("Enter ISE password: ")
    if not username or not password:
        raise ValueError("ISE username and password are required.")

    print("\nAuthorization profile values may contain sensitive configuration.")
    print("Use only with your authorised account, on a trusted network.")

    with requests.Session() as session:
        session.auth = (username, password)
        session.verify = False
        session.trust_env = False
        session.headers.update({"Accept": "application/json"})

        url = f"{BASE_URL}/authorizationprofile/name/{quote(profile_name, safe='')}"
        response = session.get(url, timeout=60, allow_redirects=False)
        response.raise_for_status()
        if 300 <= response.status_code < 400:
            raise ValueError("Unexpected API redirect; check host and port.")

        profile = response.json()["AuthorizationProfile"]
        print("\n" + "=" * 55)
        print(f"Profile Name: {profile.get('name')}")
        print(f"Profile ID: {profile.get('id')}")
        print(f"Access Type: {profile.get('accessType')}")
        print("=" * 55)
        display_attributes(profile)
        print("\n" + "=" * 55)
        print("No output file created.")


if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.HTTPError as error:
        status = error.response.status_code
        message = {
            401: "Authentication rejected.",
            403: "Insufficient ERS API permissions.",
            404: "Authorization Profile not found or API unavailable."
        }.get(status, "ISE rejected the request.")
        print(f"\nHTTP {status}: {message}")
    except requests.exceptions.RequestException as error:
        print(f"\nAPI ERROR: {error}")
    except (ValueError, KeyError, TypeError) as error:
        print(f"\nERROR: {error}")
    except KeyboardInterrupt:
        print("\nOperation cancelled.")
