# Cisco ISE Scripts

**One-time steps required:**

1. **Install Python** on your machine from the [Python Downloads page](https://www.python.org/downloads/).
2. **Install the required libraries** by running this command in CMD:
   ```bash
   python -m pip install requests pandas urllib3 openpyxl tabulate
   ```
   You can also use pip install -r requirements.txt
   
3. **Download a code editor** such as [Visual Studio Code](https://code.visualstudio.com/download) or [Geany](https://www.geany.org/) (Geany is recommended for simplicity if you are new to VS Code).

---

**Running the scripts:**

To run any script, open it in Visual Studio Code or Geany and click **Run**. You will always be prompted to enter your **ERS Read-Only Account Username and Password**.

* **`Get_All_MAC_Addreses_in_Endpoint_Group.py`**  
  Retrieves all MAC addresses belonging to a specific Endpoint Group and saves the results to an Excel file. When prompted, enter the group name exactly as it is configured in Cisco ISE.

* **`Get_iPSK_Group_Password.py`**  
  Retrieves the password for any iPSK group. When prompted, enter the group name exactly as it is configured in Cisco ISE.

* **`Investigate_Authentication_Failures.py`**  
  Quickly finds the ISE reason for authentication failures over the last 24 hours. Just enter the target MAC address when prompted.

* **`Get_NAD.py`**  
  Helps you count NADs by location and model, or search for a specific NAD. When run, it retrieves all NADs and displays a numbered menu of options—just type the option number you want.

---

> **Important Note:** Remember to edit each script with your **ISE PAN IP address** before running it. If you are using an API call for MnT, enter the IP address for that MnT node (if a single ISE node holds both PAN and MnT personas, that single IP is enough for all scripts).
