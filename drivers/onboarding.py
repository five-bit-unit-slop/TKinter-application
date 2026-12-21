# backend voor Midas z'n onboarding schermen, geen tkinter troep hier
import json
import os
import re
import select
import socket
import sys
import time

from drivers import mitm

# in een windowed build zijn stdout en stderr None, nus_client schrijft daar tijdens het scannen
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

SCAN_TIMEOUT = 12 # pico adverteert 5 min in setup mode
WACHT_TIMEOUT = 45
HUB_TOKEN_FORMAT = re.compile(r"5bus_h_[0-9a-f]{64}")

DMZ_SETUP_MAGIC = b"DMZ_SETUP_V1"
DMZ_DISCOVER_MAGIC = b"DMZ_DISCOVER_V1"
DMZ_SETUP_PORT = 5005
DMZ_BLE_NAAM = "DMZ_setup_ble"
MQTT_PORT = 1883
NETWERK_TIMEOUT = 3

# per sensor wat er op MITM moet staan, de pico vertelt zelf welke er gekozen zijn
SENSOREN = {
    "pir": {"sensor": "pir", "type": "motion", "unit": "bool"},
    "ldr": {"sensor": "ldr", "type": "light", "unit": "raw"},
    "button": {"sensor": "button", "type": "button", "unit": "bool"},
}


def _sensorlijst(sensoren=None): # namen uit de pico, onbekende eruit, leeg = alles
    if not sensoren:
        return list(SENSOREN)

    gekozen = [naam for naam in sensoren if naam in SENSOREN]
    return gekozen or list(SENSOREN)


def _is_text(value, max_length):
    return isinstance(value, str) and 0 < len(value.strip()) <= max_length


def _dmz_antwoord(regel):
    if regel.startswith("ok,setup,"):
        return regel.split(",", 2)[2]

    if regel.startswith("err,setup,"):
        raise OSError(regel.split(",", 2)[2])

    if not regel:
        raise OSError("geen antwoord van de dmz")

    raise OSError("raar antwoord van de dmz: " + regel)


def _lees_tcp_regel(conn, timeout):
    conn.settimeout(timeout)
    data = b""

    while b"\n" not in data:
        deel = conn.recv(4096)

        if not deel:
            break

        data += deel

        if len(data) > 65536:
            raise OSError("DMZ antwoord is te groot")

    return data.split(b"\n", 1)[0].decode("utf-8", "replace").strip()


def provision_pico(token, apparaat, gateway_id="", sensoren=None):
    # provision-device maakt ook bij een bestaande naam een nieuw device, een keer klikken is genoeg
    if not isinstance(apparaat, str) or not _is_text(apparaat, 128):
        raise ValueError("Vul een geldige apparaatnaam in (max 128 tekens).")
    if gateway_id and (not isinstance(gateway_id, str) or not gateway_id.strip()):
        raise ValueError("Ongeldige gateway id.")

    gekozen = _sensorlijst(sensoren)
    sensors = {str(index): dict(SENSOREN[naam]) for index, naam in enumerate(gekozen, 1)}
    return mitm.provision_device(token, apparaat.strip(), sensors, gateway_id=gateway_id.strip() if gateway_id else "")


def registreer_pico(token, apparaat, gateway_id, sensoren=None): # nieuwe pico aanmaken of bestaande op de gekozen sensoren zetten
    if not isinstance(token, str) or not token:
        raise ValueError("Het token ontbreekt.")
    if not isinstance(apparaat, str) or not _is_text(apparaat, 128):
        raise ValueError("Vul een geldige apparaatnaam in (max 128 tekens).")
    if not isinstance(gateway_id, str) or not gateway_id.strip():
        raise ValueError("Gateway ID ontbreekt.")

    gekozen = _sensorlijst(sensoren)
    sensors = {str(index): dict(SENSOREN[naam]) for index, naam in enumerate(gekozen, 1)}
    data = mitm.get_inventory(token)
    bestaand = None

    for gateway in data.get("gateways", []):
        if gateway.get("gateway_id") != gateway_id.strip():
            continue

        for device in gateway.get("devices", []):
            if device.get("name") == apparaat.strip():
                bestaand = device
                break

        if bestaand is not None:
            break

    if bestaand is None:
        return mitm.provision_device(token, apparaat.strip(), sensors, gateway_id=gateway_id.strip())

    mitm.update_device(token, apparaat.strip(), sensors, gateway_id=gateway_id.strip())

    for sensor in bestaand.get("sensors", []): # sensoren die niet meer op de pico zitten eruit
        if sensor.get("name") not in gekozen:
            mitm.delete_item(token, gateway_id.strip(), device_id=bestaand["id"], sensor_id=sensor["id"])


def maak_dmz_config(hub_token, apparaat, mqtt_host="localhost", mqtt_username="", mqtt_password="", sensoren=None):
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
        "sensoren": {naam: SENSOREN[naam]["unit"] for naam in _sensorlijst(sensoren)},
        "batch_seconden": 5,
        "stuur_alerts": True,
        "server_url": mitm.BASE_URL + "/api/sensor-data",
        "hub_token": hub_token
    }


def _lokale_ipv4():
    adressen = ["127.0.0.1"] # lokaal testen en mock

    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if ip not in adressen:
                adressen.append(ip)
    except OSError:
        pass

    return adressen


def zoek_dmz_netwerk(timeout=NETWERK_TIMEOUT):
    sockets = []

    for ip in _lokale_ipv4():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

        try:
            sock.bind((ip, 0)) # per interface, anders gaat 255.255.255.255 maar een kant op
        except OSError:
            sock.close()
            continue

        sock.setblocking(False)
        sockets.append((sock, ip.startswith("127.")))

    if not sockets: # hopeloos geval, gewoon proberen zonder bind
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setblocking(False)
        sockets.append((sock, False))

    deadline = time.time() + timeout
    verstuurd = False
    volgende = 0
    alle_sockets = [sock for sock, _ in sockets]
    dmz = None
    broker = None

    try:
        while time.time() < deadline:
            if time.time() >= volgende: # broadcast een paar keer, udp mag best kwijt raken
                for sock, lokaal in sockets:
                    host = "127.0.0.1" if lokaal else "255.255.255.255"

                    for magic in (DMZ_SETUP_MAGIC, DMZ_DISCOVER_MAGIC): # setup voor de dmz, discover voor de broker-login
                        try:
                            sock.sendto(magic, (host, DMZ_SETUP_PORT))
                            verstuurd = True
                        except OSError:
                            pass

                volgende = time.time() + 1

            wacht = max(0.0, min(0.5, deadline - time.time()))
            lezen, _, _ = select.select(alle_sockets, [], [], wacht)

            for sock in lezen:
                try:
                    data, adres = sock.recvfrom(1024)
                except OSError: # windows gooit connection reset als er niks op de poort luistert
                    time.sleep(0.05)
                    continue

                try:
                    antwoord = json.loads(data.decode("utf-8", "replace"))
                except ValueError:
                    continue

                if not isinstance(antwoord, dict):
                    continue

                if antwoord.get("service") == "dmz-setup":
                    dmz = {
                        "ip": antwoord.get("ip") or adres[0],
                        "port": int(antwoord.get("port", DMZ_SETUP_PORT)),
                        "ble": antwoord.get("ble", DMZ_BLE_NAAM)
                    }
                elif antwoord.get("service") == "dmz" and antwoord.get("ip") and antwoord.get("mqtt_user"):
                    broker = {
                        "ip": antwoord["ip"],
                        "poort": int(antwoord.get("mqtt_port", MQTT_PORT)),
                        "user": antwoord.get("mqtt_user"),
                        "password": antwoord.get("mqtt_password")
                    }

                if dmz is not None and broker is not None: # app weet waar de dmz is, straks geven we dit via ble aan de pico
                    dmz["broker"] = broker
                    return dmz
    finally:
        for sock, _ in sockets:
            sock.close()

    if dmz is not None:
        dmz["broker"] = broker
        return dmz

    if not verstuurd:
        raise OSError("DMZ zoeken op netwerk lukte niet, check je netwerk")

    return None


def stuur_dmz_config(dmz, config, timeout=10):
    if not isinstance(dmz, dict) or not _is_text(dmz.get("ip"), 255):
        raise ValueError("Geen DMZ gevonden om de config naar te sturen.")
    if not isinstance(config, dict) or not isinstance(config.get("hub_token"), str) or not HUB_TOKEN_FORMAT.fullmatch(config["hub_token"]):
        raise ValueError("Deze config bevat geen geldig hubtoken.")

    try:
        poort = int(dmz.get("port", DMZ_SETUP_PORT))
    except (TypeError, ValueError):
        raise ValueError("Ongeldige DMZ poort.") from None

    regel = json.dumps(config, separators=(",", ":")) + "\n"

    try:
        with socket.create_connection((dmz["ip"], poort), timeout=timeout) as conn:
            conn.sendall(regel.encode("utf-8"))
            antwoord = _lees_tcp_regel(conn, timeout)
    except OSError as e:
        raise OSError("DMZ niet bereikbaar: " + str(e)) from None

    return _dmz_antwoord(antwoord)


def stuur_dmz_config_ble(config, naam=DMZ_BLE_NAAM, log=print):
    if not isinstance(config, dict) or not isinstance(config.get("hub_token"), str) or not HUB_TOKEN_FORMAT.fullmatch(config["hub_token"]):
        raise ValueError("Deze config bevat geen geldig hubtoken.")

    try:
        from nus_client import connect
    except ImportError:
        raise ValueError("nus-client-plus ontbreekt. Run: pip install -r requirements.txt") from None

    log("[BT] zoeken naar " + naam)

    try:
        verbinding = connect(name=naam, timeout=SCAN_TIMEOUT)
    except TimeoutError:
        raise OSError("dmz niet gevonden, staat ie in setup mode?") from None

    with verbinding as conn:
        log("[BT] verbonden, config sturen")
        conn.write(json.dumps(config, separators=(",", ":")) + "\n")

        buffer = ""
        while True:
            data = conn.read(timeout=WACHT_TIMEOUT)

            if not data:
                raise OSError("geen antwoord van de dmz")

            buffer += data.decode("utf-8", "replace")

            while "\n" in buffer:
                regel, buffer = buffer.split("\n", 1)
                regel = regel.strip()

                if not regel:
                    continue

                log("[BT] " + regel)
                return _dmz_antwoord(regel)


def _wacht_op_ble(conn, verwacht, log):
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

            if regel.startswith(verwacht):
                return regel

            if regel.startswith("err,"):
                raise OSError(regel)


def onboard_pico(pico_naam, ssid, wachtwoord, broker=None, log=print, bij_sensoren=None):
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
    if broker is not None:
        if not isinstance(broker, dict) or not _is_text(broker.get("ip"), 255):
            raise ValueError("Ongeldige dmz-gegevens voor de pico.")
        try:
            broker = {
                "ip": broker["ip"].strip(),
                "poort": int(broker.get("poort", MQTT_PORT)),
                "user": broker.get("user") or "",
                "password": broker.get("password") or ""
            }
        except (TypeError, ValueError):
            raise ValueError("Ongeldige mqtt-poort voor de pico.") from None

    log("[BT] zoeken naar " + pico_naam.strip())

    try:
        verbinding = connect(name=pico_naam.strip(), timeout=SCAN_TIMEOUT)
    except TimeoutError:
        raise OSError("pico niet gevonden, staat ie in setup mode?") from None

    with verbinding as conn:
        sensoren = list(SENSOREN) # oude pico kent de vraag niet, dan registreren we alles

        try: # welke sensoren er bij het flashen gekozen zijn
            conn.write("sensoren\n")
            regel = _wacht_op_ble(conn, "ok,sensoren,", log)
            gekozen = [naam for naam in regel.split(",", 2)[2].split(",") if naam in SENSOREN]

            if gekozen:
                sensoren = gekozen
        except OSError as e:
            log("[BT] sensoren vragen lukte niet: " + str(e))

        if bij_sensoren is not None:
            bij_sensoren(sensoren)

        if broker is not None:
            log("[BT] verbonden, dmz-gegevens sturen")
            conn.write("broker," + json.dumps(broker, separators=(",", ":")) + "\n")
            _wacht_op_ble(conn, "ok,broker", log)

        log("[BT] verbonden, wifi sturen")
        conn.write("wifi," + ssid + "," + wachtwoord + "\n") # pico pakt zelf alles na de tweede komma als wachtwoord
        regel = _wacht_op_ble(conn, "ok,wifi,", log)
        return regel.split(",", 2)[2]
