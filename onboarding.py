# backend voor Midas z'n onboarding schermen, geen tkinter troep hier
import json
import os
import re

import mitm

SCAN_TIMEOUT = 12 # pico adverteert 5 min in setup mode
WACHT_TIMEOUT = 45
HUB_TOKEN_FORMAT = re.compile(r"5bus_h_[0-9a-f]{64}")

# de pico firmware stuurt alleen pir en ldr, dus die zetten we vast
SENSOREN = (
    {"sensor": "pir", "type": "motion", "unit": "bool"},
    {"sensor": "ldr", "type": "light", "unit": "raw"},
)


def _is_text(value, max_length):
    return isinstance(value, str) and 0 < len(value.strip()) <= max_length


def _write_secret(bestand, inhoud):
    if not isinstance(bestand, (str, os.PathLike)) or not str(bestand).strip():
        raise ValueError("Kies een bestandsnaam.")

    # meteen 600, het hubtoken en mqtt wachtwoord hoeven niet voor iedereen leesbaar te zijn
    fd = os.open(bestand, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        if os.name != "nt":
            os.fchmod(fd, 0o600)
        file.write(inhoud)


def provision_pico(hub_token, apparaat):
    # provision-device maakt ook bij een bestaande naam een nieuw device, een keer klikken is genoeg
    if not isinstance(apparaat, str) or not _is_text(apparaat, 128):
        raise ValueError("Vul een geldige apparaatnaam in (max 128 tekens).")

    sensors = {str(index): dict(sensor) for index, sensor in enumerate(SENSOREN, 1)}
    return mitm.provision_device(hub_token, apparaat.strip(), sensors)


def maak_dmz_config(hub_token, apparaat, mqtt_host="localhost", mqtt_username="", mqtt_password=""):
    if not isinstance(hub_token, str) or not HUB_TOKEN_FORMAT.fullmatch(hub_token):
        raise ValueError("Ongeldig hubtoken.")
    if not isinstance(apparaat, str) or not _is_text(apparaat, 128):
        raise ValueError("Vul een geldige apparaatnaam in (max 128 tekens).")
    if not isinstance(mqtt_host, str) or not _is_text(mqtt_host, 255):
        raise ValueError("Vul een geldige MQTT host in.")
    if not isinstance(mqtt_username, str) or len(mqtt_username) > 255:
        raise ValueError("Ongeldige MQTT gebruikersnaam.")
    if not isinstance(mqtt_password, str) or len(mqtt_password) > 255:
        raise ValueError("Ongeldig MQTT wachtwoord.")

    return {
        "pico_name": "PICO_setup_ble",
        "scan_timeout": 12,
        "wifi_ssid": "", # doet de tkinter app zelf via ble
        "mqtt_host": mqtt_host.strip(),
        "mqtt_username": mqtt_username,
        "mqtt_password": mqtt_password,
        "topic": "pico/#",
        "apparaat": apparaat.strip(),
        "sensoren": {sensor["sensor"]: sensor["unit"] for sensor in SENSOREN},
        "batch_seconden": 5,
        "stuur_alerts": True,
        "server_url": mitm.BASE_URL + "/api/sensor-data",
        "hub_token": hub_token
    }


def save_dmz_config(bestand, config):
    verplicht = {"mqtt_host", "mqtt_username", "mqtt_password", "topic", "apparaat", "sensoren", "batch_seconden", "stuur_alerts", "server_url", "hub_token"}
    if not isinstance(config, dict) or not verplicht.issubset(config):
        raise ValueError("Ongeldige DMZ config.")
    if not isinstance(config["hub_token"], str) or not HUB_TOKEN_FORMAT.fullmatch(config["hub_token"]):
        raise ValueError("Deze config bevat geen geldig hubtoken.")

    inhoud = json.dumps(config, indent=4, ensure_ascii=False) + "\n"
    _write_secret(bestand, inhoud)


def onboard_pico(pico_naam, ssid, wachtwoord, log=print):
    try:
        from nus_client import connect
    except ImportError:
        raise ValueError("nus-client-plus ontbreekt. Run: pip install -r requirements.txt") from None

    if not isinstance(pico_naam, str) or not _is_text(pico_naam, 64):
        raise ValueError("Vul de naam in waarop de pico adverteert.")
    if not isinstance(ssid, str) or not ssid.strip() or len(ssid.encode("utf-8")) > 32:
        raise ValueError("SSID is leeg of langer dan 32 bytes.")
    if "," in ssid or "\n" in ssid or "\r" in ssid:
        raise ValueError("Geen komma of enter in de SSID.")
    if not isinstance(wachtwoord, str) or not wachtwoord:
        raise ValueError("Vul het wifi wachtwoord in.")
    if len(wachtwoord) > 64:
        raise ValueError("Wifi wachtwoord is te lang.")
    if "\n" in wachtwoord or "\r" in wachtwoord:
        raise ValueError("Geen enter in het wifi wachtwoord.")

    log("[BT] zoeken naar " + pico_naam.strip())

    try:
        verbinding = connect(name=pico_naam.strip(), timeout=SCAN_TIMEOUT)
    except TimeoutError:
        raise OSError("pico niet gevonden, staat ie in setup mode?") from None

    with verbinding as conn:
        log("[BT] verbonden, wifi sturen")
        conn.write("wifi," + ssid + "," + wachtwoord + "\n") # pico pakt zelf alles na de tweede komma als wachtwoord

        buffer = ""
        while True:
            data = conn.read(timeout=WACHT_TIMEOUT)

            if not data:
                raise OSError("geen antwoord van de pico")

            buffer += data.decode("utf-8", "replace")

            while "\n" in buffer:
                regel, buffer = buffer.split("\n", 1)
                regel = regel.strip()

                if not regel:
                    continue

                log("[BT] " + regel)

                if regel.startswith("ok,wifi,"):
                    return regel.split(",", 2)[2]

                if regel.startswith("err,"):
                    raise OSError(regel)
