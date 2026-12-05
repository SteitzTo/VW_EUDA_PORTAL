# VW_EUDA_PORTAL

Dataconnector for the VW Concern EUDA PORTAL to downllad the ZIP File.

# VW EUDA PORTAL

To Downlaod your Data you have to register at the VW EUDA Portal (https://eu-data-act.vwgroup-datahub.com/de/de/login.html)

Register your Account and chose your CarBrand and register your Car

Log in and request a Customized Data Packet for All Data Cluster and generate that File every 15 mins. 

# Install Eudadata

Clone the repository to your Raspi

Edit the .env with your Login Credentials from the EUDA Portal

In the Terminal use : python3 eudata_download.py

Now the Zip File with your Data is download to your PC




