# VW_EUDA_PORTAL Data Connector

Dataconnector for the VW Concern EUDA PORTAL to download the ZIP File with your Cardata.

# VW EUDA PORTAL

To dowload your Data you have to register at the VW EUDA Portal (https://eu-data-act.vwgroup-datahub.com/de/de/login.html)

Register your Account and choose your CarBrand and register your Car.

Log in and request a Customized Data Packet for All Data Cluster and generate that file every 15 minutes.

# Install Eudata

Clone the repository to your Raspi
switch to:

```
cd /eudata
nano .env
```

Edit the .env with your Login credentials from the EUDA Portal.

inside the .env File:
```
VW_USER=[YOURE-MAIL]
VW_PASSWORD=[YOURPASSWORD]
VW_BRAND=CUPRA
VW_COUNTRY=de
VW_LANGUAGE=de
```
STRG-O to Save, STRG-X to exit the nano editor.




In the Terminal use : 
```
python3 eudata_download.py --ounce
```

Now the Zip File with your Data is download to your PC and stores in the Folder /zips.

If you want to automatic download ever 15 minutes, use a cronjob to trigger the script.

# Credits

This Connector ist based on Jernej Fijačko CarConnectivity-connector-vw-eu-data-act
(https://github.com/mikrohard/CarConnectivity-connector-vw-eu-data-act)
and are modified with Claudecode to my needs.

Thank you Jernej







