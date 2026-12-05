#!/usr/bin/env python3
"""Lädt die jeweils neueste ZIP-Datei aus dem VW EU Data Act Portal herunter.

Nutzt den Login-Client (euda_client.py + brands.py) aus dem MIT-lizenzierten
Paket carconnectivity-connector-vw-eu-data-act von mikrohard.

Konfiguration über Umgebungsvariablen:
    VW_USER, VW_PASSWORD        VW-ID (Pflicht)
    VW_BRAND                    Standard: CUPRA
    VW_COUNTRY / VW_LANGUAGE    Standard: de / de
    VW_VIN                      optional, wenn mehrere Fahrzeuge im Konto sind
    EUDA_DIR                    Zielordner, Standard: ~/eudata/zips
    EUDA_KEEP                   Anzahl behaltener ZIPs, Standard: 48

Aufruf:
    python3 eudata_download.py --once   # einmal laden und beenden (Test)
    python3 eudata_download.py          # Dauerbetrieb, ca. alle 15 Minuten
"""
import argparse
import io
import logging
import os
import shutil
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import euda_client
from euda_client import (DOWNLOAD_PATH, NO_CONTENT_SUFFIX, ApiError, AuthError,
                         EudaApiClient, _raise_for_status)
from errors import TooManyRequestsError

# VW bittet darum, sich mit einem eigenen Produkt-Token zu melden.
euda_client.USER_AGENT = "eudata-pi-downloader/1.0"

REQUEST_TYPE = "partial"          # kontinuierliche 15-Minuten-Lieferung
PUBLISH_INTERVAL = timedelta(minutes=15)
SAFETY_MARGIN = timedelta(seconds=90)

log = logging.getLogger("eudata")


class PortalClient(EudaApiClient):
    """Erweitert den Client um den Roh-Download der ZIP-Datei."""

    def download_zip(self, vin: str, identifier: str, name: str) -> bytes:
        self.ensure_login()
        path = DOWNLOAD_PATH.format(vin=vin, identifier=identifier)
        headers = {"filename": name, "type": REQUEST_TYPE}
        resp = self._portal_get(path, headers=headers)
        if resp.status_code in (401, 403):
            self._logged_in = False
            self.login()
            resp = self._portal_get(path, headers=headers)
        _raise_for_status(resp, f"Download {name}")
        return resp.content


def find_identifier(node) -> Optional[str]:
    """Sucht den Schlüssel 'Identifier' (egal wie verschachtelt) in den Metadaten."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key.lower() == "identifier" and isinstance(value, (str, int)):
                return str(value)
        for value in node.values():
            found = find_identifier(value)
            if found:
                return found
    elif isinstance(node, list):
        for value in node:
            found = find_identifier(value)
            if found:
                return found
    return None


def parse_ts(value) -> Optional[datetime]:
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def pick_vehicle(client: PortalClient, wanted_vin: str) -> str:
    vehicles = client.list_vehicles()
    if wanted_vin:
        vehicles = [v for v in vehicles if v["vin"] == wanted_vin]
    if not vehicles:
        raise ApiError("Kein Fahrzeug im Portal gefunden (Einwilligung/VIN prüfen)")
    if len(vehicles) > 1:
        log.warning("Mehrere Fahrzeuge gefunden, nehme das erste. VW_VIN setzen, um zu wählen.")
    return vehicles[0]["vin"]


def get_identifier(client: PortalClient, vin: str) -> str:
    meta = client.get_metadata(vin, REQUEST_TYPE)
    ident = find_identifier(meta)
    if not ident:
        keys = sorted(meta) if isinstance(meta, dict) else type(meta).__name__
        raise ApiError(f"Kein 'Identifier' in den Metadaten gefunden (Schlüssel: {keys})")
    return ident


def cleanup(out_dir: Path, keep: int) -> None:
    files = sorted(out_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime)
    files = [f for f in files if f.name != "latest.zip"]
    for old in files[:-keep]:
        old.unlink(missing_ok=True)


def fetch_latest(client: PortalClient, vin: str, ident: str,
                 out_dir: Path, keep: int) -> Optional[datetime]:
    """Lädt die neueste ZIP, falls neu. Gibt deren Erzeugungszeit zurück."""
    datasets = client.list_datasets(vin, ident, REQUEST_TYPE)
    if not datasets:
        log.info("Noch keine Dateien im Portal")
        return None
    datasets.sort(key=lambda d: parse_ts(d.get("createdOn")) or datetime.min.replace(tzinfo=timezone.utc),
                  reverse=True)
    newest = datasets[0]
    name = Path(str(newest.get("name", ""))).name   # nur der Dateiname, kein Pfad
    created = parse_ts(newest.get("createdOn"))
    if not name:
        raise ApiError(f"Eintrag ohne Dateiname: {newest}")
    if name.endswith(NO_CONTENT_SUFFIX):
        log.warning("Neueste Datei %s enthält keine Daten (No Content Found), übersprungen", name)
        return created
    target = out_dir / name
    if target.exists():
        log.info("%s ist schon vorhanden", name)
        return created

    raw = client.download_zip(vin, ident, name)
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:          # wirft BadZipFile bei kaputter Datei
        if not any(n.lower().endswith(".json") for n in zf.namelist()):
            raise ApiError(f"{name} enthält keine JSON-Datei")
    tmp = target.with_suffix(".part")
    tmp.write_bytes(raw)
    tmp.replace(target)

    latest_tmp = out_dir / "latest.zip.part"
    shutil.copyfile(target, latest_tmp)
    latest_tmp.replace(out_dir / "latest.zip")

    log.info("Gespeichert: %s (%d Bytes, erzeugt %s)", target, len(raw), created)
    cleanup(out_dir, keep)
    return created


def seconds_until_next(created: Optional[datetime]) -> int:
    if created is None:
        return 900
    due = created + PUBLISH_INTERVAL + SAFETY_MARGIN
    wait = (due - datetime.now(timezone.utc)).total_seconds()
    return int(min(max(wait, 120), 1000))   # überfällig: alle 2 Minuten nachsehen

def load_env(path: Path = Path(__file__).resolve().parent / ".env") -> None:
    """Liest KEY=VALUE-Zeilen aus der .env; bereits gesetzte Variablen bleiben erhalten."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)

def main() -> int:
    load_env()
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="einmal laden und beenden")
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    user = os.environ.get("VW_USER")
    password = os.environ.get("VW_PASSWORD")
    if not user or not password:
        log.error("VW_USER und VW_PASSWORD müssen gesetzt sein")
        return 2
    out_dir = Path(os.environ.get("EUDA_DIR", "~/eudata/zips")).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    keep = int(os.environ.get("EUDA_KEEP", "48"))

    client = PortalClient(user, password,
                          country=os.environ.get("VW_COUNTRY", "de"),
                          language=os.environ.get("VW_LANGUAGE", "de"),
                          brand=os.environ.get("VW_BRAND", "CUPRA"))
    vin = ident = None
    auth_backoff = 600
    exit_code = 0
    try:
        while True:
            try:
                if not vin:
                    vin = pick_vehicle(client, os.environ.get("VW_VIN", ""))
                if not ident:
                    ident = get_identifier(client, vin)
                created = fetch_latest(client, vin, ident, out_dir, keep)
                wait = seconds_until_next(created)
                auth_backoff = 600
                exit_code = 0
            except TooManyRequestsError as err:
                wait = max(err.retry_after or 0, 900)
                log.warning("Portal drosselt (429), warte %d s", wait)
                exit_code = 1
            except AuthError as err:
                wait = auth_backoff
                auth_backoff = min(auth_backoff * 2, 3600)
                log.error("Login-Problem: %s – nächster Versuch in %d s", err, wait)
                exit_code = 1
            except (ApiError, zipfile.BadZipFile) as err:
                wait = 300
                log.error("Fehler: %s – nächster Versuch in %d s", err, wait)
                exit_code = 1
            if args.once:
                return exit_code
            log.info("Nächste Prüfung in %d s", wait)
            time.sleep(wait)
    except KeyboardInterrupt:
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
