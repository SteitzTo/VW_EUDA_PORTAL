# VW_EUDA_PORTAL

Dataconnector for the VW Concern EUDA PORTAL to downllad the ZIP File.

# VW EUDA PORTAL

To Downlaod your Data you have to register at the VW EUDA Portal (https://eu-data-act.vwgroup-datahub.com/de/de/login.html)

Register your Account and chose your CarBrand and register your Car

Log in and request a Customized Data Packet for All Data Cluster and generate that File every 15 mins. 

# Install Eudadata

Clone the repository to your Raspi

```
cd /eudaportal
nano .env
```
inside the .env File:
Edit the .env with your Login Credentials from the EUDA Portal

```
VW_USER=[YOUREMAIL]
VW_PASSWORD=[YOURPASSWORD]
VW_BRAND=CUPRA
VW_COUNTRY=de
VW_LANGUAGE=de
```
STRG-O to Save, STRG-X to exit the nano editor.




In the Terminal use : 
```
python3 eudata_download.py
```

Now the Zip File with your Data is download to your PC and stores in the Folder /zips"

Ff you want to automatic download ever 15 mins use a cronjob to trigger the script.








