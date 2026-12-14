# backend voor Midas z'n onboarding schermen, geen tkinter troep hier
import json
import os
import re
import uuid

import mitm

onboarding_bestand = os.path.join(os.path.dirname(os.path.abspath(__file__)), "onboarding.json")
HUB_TOKEN_FORMAT = re.compile(r"5bus_h_[0-9a-f]{64}")


def _is_text(value, max_length):
    return isinstance(value, str) and 0 < len(value.strip()) <= max_length


def _check_dmz_db(dmz_db):
    if not _is_text(dmz_db, 4096) or "\n" in dmz_db or "\r" in dmz_db:
        raise ValueError("Ongeldig pad voor DMZ_DB.")


def _clean_sensors(sensors):
    if not isinstance(sensors, (list, tuple)) or not 1 <= len(sensors) <= 100:
        raise ValueError("Voeg minimaal 1 en maximaal 100 sensors toe.")

    result = {}
    namen = set()

    for index, item in enumerate(sensors, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Sensor {index} is ongeldig.")

        naam = item.get("sensor", "")
        sensor_type = item.get("type", "")
        unit = item.get("unit", "")

        if isinstance(naam, str):
            naam = naam.strip()
        if isinstance(sensor_type, str):
            sensor_type = sensor_type.strip()
        if isinstance(unit, str):
            unit = unit.strip()

        if not _is_text(naam, 64):
            raise ValueError(f"Sensor {index} heeft geen geldige naam (max 64 tekens).")
        if naam in namen:
            raise ValueError(f"Sensor '{naam}' staat er dubbel in.")
        if not _is_text(sensor_type, 255):
            raise ValueError(f"Sensor '{naam}' heeft geen geldig type.")
        if not _is_text(unit, 16):
            raise ValueError(f"Sensor '{naam}' heeft geen geldige unit (max 16 tekens).")

        namen.add(naam)
        result[str(index)] = {"sensor": naam, "type": sensor_type, "unit": unit}

    return result


def _write_secret(bestand, inhoud):
    if not isinstance(bestand, (str, os.PathLike)) or not str(bestand).strip():
        raise ValueError("Kies een bestandsnaam.")

    # meteen 600 zetten, het wifi wachtwoord en hubtoken hoeven niet voor iedereen leesbaar te zijn
    fd = os.open(bestand, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        if os.name != "nt":
            os.fchmod(fd, 0o600)
        file.write(inhoud)


def make_dmz_env(hub_token, dmz_db="queue.db"):
    _check_dmz_db(dmz_db)
    if not isinstance(hub_token, str) or not HUB_TOKEN_FORMAT.fullmatch(hub_token):
        raise ValueError("Ongeldig hubtoken.")

    return (
        f"MITM_BASE_URL={mitm.BASE_URL}\n"
        f"HUB_TOKEN={hub_token}\n"
        f"DMZ_DB={dmz_db}\n"
        "BT_ENABLED=0\n"
        "BT_CHANNEL=1\n"
        "BT_ALLOWED_MAC=\n"
        "BT_KEY=\n"
    )


def onboard_dmz(token="", dmz_db="queue.db"):
    # elke call maakt een nieuwe hub (max 3), dus geen dubbelklik knop van maken :)
    # valideren voor de request, anders maak je per ongeluk een hub zonder geldige config
    _check_dmz_db(dmz_db)
    result = mitm.register_hub(token)
    hub_token = result["token"]

    return {
        "gateway_id": result["gateway_id"],
        "hub_token": hub_token, # eenmalig zichtbaar, dus nooit in onboarding.json zetten
        "dmz_env": make_dmz_env(hub_token, dmz_db)
    }


def save_dmz_env(bestand, dmz_env):
    if not isinstance(dmz_env, str) or not re.search(r"^HUB_TOKEN=5bus_h_[0-9a-f]{64}$", dmz_env, re.MULTILINE):
        raise ValueError("Deze dmz.env bevat geen geldig HUB_TOKEN.")
    _write_secret(bestand, dmz_env.rstrip() + "\n")


def make_pico_config(device_id, wifi_ssid, wifi_password, dmz_host, sensors, dmz_port=5000):
    if not _is_text(device_id, 128):
        raise ValueError("Device ID is leeg of langer dan 128 tekens.")
    if not isinstance(wifi_ssid, str) or not wifi_ssid.strip() or len(wifi_ssid.encode("utf-8")) > 32:
        raise ValueError("WiFi SSID is leeg of langer dan 32 bytes.")
    if not isinstance(wifi_password, str) or len(wifi_password) > 128:
        raise ValueError("WiFi wachtwoord is ongeldig.")
    if not _is_text(dmz_host, 255) or any(c in dmz_host for c in "/?# \t\r\n"):
        raise ValueError("Vul alleen het IP-adres of de hostname van de DMZ in.")
    if isinstance(dmz_port, bool) or not isinstance(dmz_port, int) or not 1 <= dmz_port <= 65535:
        raise ValueError("DMZ poort moet tussen 1 en 65535 liggen.")

    host = dmz_host.strip()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1] # ook ipv6 zonder brackets bewaren
    if not host:
        raise ValueError("DMZ host is leeg.")

    return {
        "version": "1.0",
        "device_id": device_id.strip(),
        "wifi_ssid": wifi_ssid.strip(),
        "wifi_password": wifi_password,
        "dmz_host": host,
        "dmz_port": dmz_port,
        "sensor_path": "/sensor", # de Flask route op de DMZ, niet de oude udp poort 8080
        "sensors": _clean_sensors(sensors)
    }


def onboard_pico(gateway_id, hub_token, device_id, wifi_ssid, wifi_password, dmz_host, sensors, dmz_port=5000):
    # provision-device maakt ook bij een bestaande naam een nieuw device, een keer klikken is genoeg
    try:
        gateway_id = str(uuid.UUID(gateway_id.strip()))
    except (ValueError, AttributeError):
        raise ValueError("Ongeldige gateway ID.") from None

    if not isinstance(hub_token, str) or not HUB_TOKEN_FORMAT.fullmatch(hub_token):
        raise ValueError("Ongeldig hubtoken.")

    config = make_pico_config(device_id, wifi_ssid, wifi_password, dmz_host, sensors, dmz_port)
    result = mitm.provision_device(hub_token, config["device_id"], config["sensors"])

    # de Pico krijgt nooit het hubtoken, dat blijft op de DMZ
    return {
        "gateway_id": gateway_id,
        "device_name": config["device_id"], # deze naam gebruikt /api/get-data
        "device_uuid": result["device_id"], # interne database id
        "sensor_ids": result["sensors"],
        "pico_config": config
    }


def save_pico_config(bestand, pico_config):
    required = {"device_id", "wifi_ssid", "wifi_password", "dmz_host", "dmz_port", "sensor_path", "sensors"}
    if not isinstance(pico_config, dict) or not required.issubset(pico_config):
        raise ValueError("Ongeldige Pico configuratie.")

    inhoud = json.dumps(pico_config, indent=4, ensure_ascii=False) + "\n"
    _write_secret(bestand, inhoud)


def load_onboarding():
    try:
        with open(onboarding_bestand, "r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_onboarding(gateway_id, device_name="", device_uuid="", dmz_host="", dmz_port=None, sensors=None):
    # alleen niet-geheime dingen om formulieren later in te vullen
    try:
        gateway_id = str(uuid.UUID(gateway_id.strip()))
    except (ValueError, AttributeError):
        raise ValueError("Ongeldige gateway ID.") from None

    data = load_onboarding()
    data["gateway_id"] = gateway_id

    if device_name:
        if not _is_text(device_name, 128):
            raise ValueError("Ongeldige device naam.")
        data["device_name"] = device_name.strip()
    if device_uuid:
        data["device_uuid"] = str(uuid.UUID(str(device_uuid)))
    if dmz_host:
        data["dmz_host"] = dmz_host.strip()
    if dmz_port is not None:
        if isinstance(dmz_port, bool) or not isinstance(dmz_port, int) or not 1 <= dmz_port <= 65535:
            raise ValueError("Ongeldige DMZ poort.")
        data["dmz_port"] = dmz_port
    if sensors is not None:
        if isinstance(sensors, dict):
            sensors = list(sensors.values())
        data["sensors"] = list(_clean_sensors(sensors).values())

    with open(onboarding_bestand, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    return data
