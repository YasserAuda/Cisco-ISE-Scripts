# Cisco-ISE-Scripts
__This line will also appear in bold.__
Cisco ISE Scripts

__This line will also appear in bold.__
One-time steps required:

1-Install Python in your machine.
https://www.python.org/downloads/

2-In CMD install the following libraries with this command:
python -m pip install requests pandas urllib3 openpyxl

3-Download Visual Studio Code or Geany (Geany is good for simplicity if you are not familiar how to use Microsoft Visual Studio Code)
https://code.visualstudio.com/download
https://www.geany.org/

__This line will also appear in bold.__
Running the script:

To run any script, open it using Visual Studio Code or Geany and click Run
You will always be asked to type your ERS Read-Only Account Username/Password

Get_All_MAC_Addreses_in_Endpoint_Group.py
This script will bring you all MAC Addresses belong to specific Endpoint Group and save the results in Excel file.
When you run this script you will need to type the group name as it is configured in Cisco ISE

Get_iPSK_Group_Password.py
This script will bring you the password for any iPSK group
When you run this script you will need to type the group name as it is configured in Cisco ISE

Investigate_Authentication_Failures.py
If you have MAC address and want, quickly find what  ISE reason for authentication falling in last 24 hours.
Just enter your MAC address 

Get_NAD.py 
This script help you to find how many NADs per loaction , model and search for spefific one if need it . 
When you run it , it will retrieved all NADs then ask what to do by list of options, you just need to write the option umber 

Just remember to edit the script with your ISE PAN IP address , if you are using API Call for MnT then type the IP address for that MnT , if your ISE Node is holding PAN & MnT personas then the IP of that node is enough to run all the scripts.
