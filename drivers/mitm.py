# MITM verbinding, tokens blijven alleen in het geheugen
import json
import os
import re
import requests

BASE_URL = os.environ.get("MITM_BASE_URL", "https://mitm-server.5bus.workers.dev").rstrip("/")
TIMEOUT = 15
USER_TOKEN_FORMAT = re.compile(r"5bus_u_[0-9a-f]{64}")
HUB_TOKEN_FORMAT = re.compile(r"5bus_h_[0-9a-f]{64}")
ACTIVATIECODE_FORMAT = re.compile(r"[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{4}-[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{4}-[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{4}") # zelfde tekens als de server

user_token = ""
token_expires = ""


def post(path, body=None, token=""):
    headers = {
        "Accept": "application/json",
        "User-Agent": "5BUS-TKinter/1.0" # cloudflare request to see difrence between me and some random behind his linux pc
    }

    if token:
        headers["Authorization"] = "Bearer " + token

    try:
        if body is None:
            response = requests.post(BASE_URL + path, headers=headers, timeout=TIMEOUT) # hubregistratie heeft geen body
        else:
            response = requests.post(BASE_URL + path, json=body, headers=headers, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise OSError(f"MITM-server niet bereikbaar: {e}") from None

    if not response.ok:
        try:
            fout_data = response.json()
            bericht = fout_data.get("error") or fout_data.get("auth") or f"MITM fout (HTTP {response.status_code})."
        except (requests.exceptions.JSONDecodeError, AttributeError):
            bericht = f"MITM fout (HTTP {response.status_code})."

        if response.status_code == 429:
            retry = response.headers.get("Retry-After", "60")
            bericht = f"Te veel verzoeken. Probeer het over {retry} seconden opnieuw."

        # echte client/auth fouten apart houden van een stukke server of verbinding
        if 400 <= response.status_code < 500 and response.status_code != 429:
            raise ValueError(bericht) from None
        raise OSError(bericht) from None

    try:
        result = response.json()
    except requests.exceptions.JSONDecodeError:
        raise OSError("MITM gaf geen geldige JSON terug. Raar maar waar.") from None

    if not isinstance(result, dict):
        raise OSError("MITM gaf een ongeldig antwoord terug.")

    return result


def login(username, password):
    global user_token, token_expires

    logout() # geen oude sessie laten hangen als de nieuwe login faalt
    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        raise ValueError("Vul een gebruikersnaam en wachtwoord in.")
    if len(username) > 255 or len(password) > 255:
        raise ValueError("Gebruikersnaam en wachtwoord mogen maximaal 255 tekens zijn.")

    result = post("/auth/login/user", {"username": username, "password": password})
    token = result.get("token", "")

    if not isinstance(token, str) or not USER_TOKEN_FORMAT.fullmatch(token):
        raise OSError("MITM gaf geen geldig gebruikerstoken terug.")

    user_token = token
    token_expires = result.get("expires_at", "")
    return result


def register(username, password, activation_code):
    if not isinstance(username, str) or not isinstance(password, str) or not isinstance(activation_code, str):
        raise ValueError("Vul een gebruikersnaam, wachtwoord en activatiecode in.")

    username = username.strip()
    activation_code = activation_code.strip().upper()

    if not username or not password or not activation_code:
        raise ValueError("Vul een gebruikersnaam, wachtwoord en activatiecode in.")
    if len(username) > 255 or len(password) > 255:
        raise ValueError("Gebruikersnaam en wachtwoord mogen maximaal 255 tekens zijn.")
    if len(activation_code) > 255:
        raise ValueError("De activatiecode is te lang.")
    if not ACTIVATIECODE_FORMAT.fullmatch(activation_code):
        raise ValueError("Ongeldige activatiecode. Gebruik het formaat XXXX-XXXX-XXXX.")

    result = post("/auth/register", {
        "username": username,
        "password": password,
        "activation_code": activation_code
    })

    if result.get("status") != "ok" or not result.get("user_id"):
        raise OSError("MITM gaf geen geldige registratie terug.")

    return result


def register_hub(token=""):
    token = token or user_token
    if not isinstance(token, str) or not token:
        raise ValueError("Log eerst in voordat je een hub registreert.")

    result = post("/auth/login/hub", token=token)

    hub_token = result.get("token", "")
    if not result.get("gateway_id") or not isinstance(hub_token, str) or not HUB_TOKEN_FORMAT.fullmatch(hub_token):
        raise OSError("MITM gaf geen geldige hubgegevens terug.")

    return result


def get_data(gateway_id, device_id, action="sensor.measurement", limit=50, token=""):
    token = token or user_token
    if not isinstance(token, str) or not token:
        raise ValueError("Log eerst in voordat je data ophaalt.")
    if action not in ("sensor.measurement", "sensor.alert"):
        raise ValueError("Actie moet sensor.measurement of sensor.alert zijn.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Limiet moet een getal tussen 1 en 100 zijn.")
    if not isinstance(gateway_id, str) or not gateway_id.strip():
        raise ValueError("Gateway ID is verplicht.")
    # device_id is hier de naam zoals "pico-001", niet de database uuid
    if not isinstance(device_id, str) or not device_id.strip() or len(device_id.strip()) > 128:
        raise ValueError("Device ID is verplicht en mag maximaal 128 tekens zijn.")

    body = {
        "version": "1.0",
        "action": action,
        "gateway_id": gateway_id.strip(),
        "device": {"id": device_id.strip()},
        "limit": limit
    }
    result = post("/api/get-data", body, token)
    key = "measurements" if action == "sensor.measurement" else "alerts"
    if not isinstance(result.get(key), list):
        raise OSError(f"MITM antwoord mist '{key}'.")
    return result

def get_inventory(token=""):
    token = token or user_token
    headers = {"Accept": "application/json","User-Agent": "5BUS-TKinter/1.0","Authorization": "Bearer " + token}
    try:
        response = requests.get(BASE_URL + "/api/inventory",headers=headers, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise OSError(f"MITM-server niet bereikbaar: {e}") from None
    if not response.ok:
        try:
            fout_data = response.json()
            bericht = fout_data.get("error", "Onbekende MITM fout.")
        except (requests.exceptions.JSONDecodeError, AttributeError):
            bericht = f"MITM fout (HTTP {response.status_code})."
        if 400 <= response.status_code < 500:
            raise ValueError(bericht) from None
        raise OSError(bericht) from None
    try:
        result = response.json()
    except requests.exceptions.JSONDecodeError:
        raise OSError("MITM gaf geen geldige JSON terug.") from None
    if not isinstance(result, dict):
        raise OSError("MITM gaf een ongeldig antwoord terug.")
    if not isinstance(result.get("gateways"), list):
        raise OSError("MITM antwoord mist de gateways.")
    return result


def provision_device(token, device_id, sensors, gateway_id=""):
    if not isinstance(token, str) or not token:
        raise ValueError("Het token ontbreekt.")
    if not USER_TOKEN_FORMAT.fullmatch(token) and not HUB_TOKEN_FORMAT.fullmatch(token):
        raise ValueError("Ongeldig token.")
    if not isinstance(device_id, str) or not device_id.strip() or len(device_id.strip()) > 128:
        raise ValueError("Device ID is leeg of langer dan 128 tekens.")
    if not isinstance(sensors, dict):
        raise ValueError("Sensors moeten een dictionary zijn.")
    if gateway_id and (not isinstance(gateway_id, str) or not gateway_id.strip()):
        raise ValueError("Gateway ID is ongeldig.")
    if USER_TOKEN_FORMAT.fullmatch(token) and not gateway_id:
        raise ValueError("Gateway ID ontbreekt.")

    body = {"device": {"id": device_id.strip()}, "sensors": sensors}
    if gateway_id: # user token heeft gateway_id nodig, hub token niet
        body["gateway_id"] = gateway_id.strip()
    result = post("/api/provision-device", body, token)
    if not result.get("device_id") or not isinstance(result.get("sensors"), dict):
        raise OSError("MITM gaf geen geldige device-registratie terug.")
    return result


def update_device(token, device_id, sensors=None, gateway_id=""):
    if not isinstance(token, str) or not token:
        raise ValueError("Het token ontbreekt.")
    if not USER_TOKEN_FORMAT.fullmatch(token) and not HUB_TOKEN_FORMAT.fullmatch(token):
        raise ValueError("Ongeldig token.")
    if not isinstance(device_id, str) or not device_id.strip() or len(device_id.strip()) > 128:
        raise ValueError("Device ID is leeg of langer dan 128 tekens.")
    if sensors is not None and not isinstance(sensors, dict):
        raise ValueError("Sensors moeten een dictionary zijn.")
    if gateway_id and (not isinstance(gateway_id, str) or not gateway_id.strip()):
        raise ValueError("Gateway ID is ongeldig.")
    if USER_TOKEN_FORMAT.fullmatch(token) and not gateway_id:
        raise ValueError("Gateway ID ontbreekt.")

    body = {"device": {"id": device_id.strip()}}
    if sensors is not None:
        body["sensors"] = sensors
    if gateway_id: # user token heeft gateway_id nodig
        body["gateway_id"] = gateway_id.strip()
    result = post("/api/update-device", body, token)
    if not result.get("device_id") or not isinstance(result.get("sensors"), dict):
        raise OSError("MITM gaf geen geldige device-update terug.")
    return result


def delete_item(token, gateway_id, device_id="", sensor_id=""):
    if not isinstance(token, str) or not token:
        raise ValueError("Log eerst in voordat je iets verwijdert.")
    if not USER_TOKEN_FORMAT.fullmatch(token):
        raise ValueError("Ongeldig token.")
    if not isinstance(gateway_id, str) or not gateway_id.strip():
        raise ValueError("Gateway ID is verplicht.")
    if sensor_id and not device_id:
        raise ValueError("Device ID is verplicht bij een sensor.")

    body = {"gateway_id": gateway_id.strip()}
    if device_id:
        body["device_id"] = device_id.strip()
    if sensor_id:
        body["sensor_id"] = sensor_id.strip()
    result = post("/api/delete", body, token)
    if result.get("status") != "ok":
        raise OSError("MITM gaf geen geldige delete-reactie terug.")
    return result


def logout():
    global user_token, token_expires
    user_token = ""
    token_expires = ""
