# lokale namen voor hubs, de MITM-server kent alleen gateway_id
import json
import os
import sys

def _bestand():
    if getattr(sys, "frozen", False): #pyinstaller eenfile, naast de exe
        map_van_app = os.path.dirname(sys.executable)
    else:
        map_van_app = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(map_van_app, "namen.json")

def laad():
    try:
        with open(_bestand(), "r", encoding="utf-8") as bestand:
            gegevens = json.load(bestand)
    except (OSError, json.JSONDecodeError):
        return {}
    return gegevens if isinstance(gegevens, dict) else {}

def hub_naam(gateway_id):
    return laad().get(gateway_id, "")

def bewaar_hub(gateway_id, naam):
    gegevens = laad()
    gegevens[gateway_id] = naam
    try:
        with open(_bestand(), "w", encoding="utf-8") as bestand:
            json.dump(gegevens, bestand, indent=4, ensure_ascii=False)
    except OSError:
        pass #naam is leuk, maar geen ramp

def verwijder_hub(gateway_id):
    gegevens = laad()
    if gegevens.pop(gateway_id, None) is None: #stond er toch niet in
        return
    try:
        with open(_bestand(), "w", encoding="utf-8") as bestand:
            json.dump(gegevens, bestand, indent=4, ensure_ascii=False)
    except OSError:
        pass #naam is leuk, maar geen ramp
