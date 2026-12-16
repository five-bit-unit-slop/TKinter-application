#ballz
#V3.0.0 onboarding: queue, stapjes en de losse login eruit gesloopt. dit draait alleen nog vanuit main.py
import os
import sys
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox

from PIL import Image, ImageTk

from drivers import mitm, namen, onboarding

#vars
if getattr(sys, "frozen", False): #pyinstaller eenfile
    map_van_app = sys._MEIPASS
else:
    map_van_app = os.path.dirname(os.path.abspath(__file__))
ico_bestand = os.path.join(map_van_app, "aegis.ico")
dmz_afbeelding = os.path.join(map_van_app, "assets", "onboarding", "DMZ.png")
pico_afbeelding = os.path.join(map_van_app, "assets", "onboarding", "PICO.png")

hub_naam = "DMZ hub" #lokale weergavenaam, de server kent alleen gateway_id
sensor_naam = "AEGIS Pico" #zo heet de sensor in AEGIS, de hub setup maakt hem meteen mee aan
pico_ble_naam = "PICO_setup_ble" #zo adverteert de pico in setup mode
token_kwijt = "De hub is aangemaakt, maar de config is nog niet naar de DMZ gestuurd.\nHet hubtoken kan je daarna niet meer terughalen. Toch doorgaan?"
pico_nog_niet = "De hub is aangemaakt en de config is verstuurd, maar de Pico is nog niet gekoppeld.\nToch stoppen?"
pico_geen_wifi = "De Pico staat al geregistreerd op MITM, maar heeft nog geen wifi.\nToch stoppen?"

accent = "#007fff"
grijs = "#667586"
rood = "#b42318"
groen = "#2e9e6b"
font_kicker = ("Segoe UI", 8, "bold")
font_titel = ("Segoe UI", 18, "bold")

win = None
frame = None
ingelogd_als = ""
bezig = False #thread loopt nog, dan mag het venster niet dicht
hub = None #wat mitm teruggeeft, het token zie je maar 1 keer
config = None
provision_klaar = False
hub_verzonden = False
pico_gekoppeld = False
dmz_broker = None #ip + mqtt-login van de dmz, gaat straks via ble naar de pico

#losse pico flow
pico_hubs = [] #gateways van de gebruiker
pico_gateway = "" #gekozen gateway_id
pico_geregistreerd = False #device en sensoren staan al op MITM

#tk variabelen, pas in open_onboarding gemaakt want ze hebben een venster nodig
hub_naam_var = None
sensor_naam_var = None
wifi_ssid = None
wifi_wachtwoord = None
pico_hub_box = None #combobox met hubs

#widgets van het bezig scherm, de thread schrijft er via after() in
status_label = None
balk = None
onder_frame = None

dmz_foto = None #moet blijven leven zolang het venster bestaat
pico_foto = None


#functions
def foto_laden(bestand, formaat):
    try:
        plaatje = Image.open(bestand).convert("RGBA")
        plaatje = plaatje.crop(plaatje.getbbox()) #transparante rand eraf, anders is ie piepklein
        plaatje.thumbnail(formaat, Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(plaatje, master=win)
    except OSError:
        return None #geen plaatje, dan maar zonder

def stijl_laden():
    stijl = ttk.Style(win)
    # zwarte tekst op de blauwe knop, net als in main.py; dan blijft het leesbaar ook als het thema niet geladen is
    stijl.configure("Groot.Accent.TButton", foreground="#000000", font=("Segoe UI", 11, "bold"), padding=(12, 10))

def nieuw_scherm():
    global frame, status_label, balk, onder_frame
    if frame is not None:
        frame.destroy()
    status_label = None
    balk = None
    onder_frame = None
    frame = ttk.Frame(win, padding=(28, 24, 28, 18))
    frame.pack(fill="both", expand=True)
    return frame

def kop(f, kicker, titel, tekst=""):
    ttk.Label(f, text=kicker, foreground=accent, font=font_kicker).pack(anchor="w")
    ttk.Label(f, text=titel, font=font_titel).pack(anchor="w", pady=(2, 0))
    if tekst:
        ttk.Label(f, text=tekst, foreground=grijs, wraplength=400, justify="left").pack(anchor="w", pady=(4, 0))

def veld(f, label, var, geheim=False):
    ttk.Label(f, text=label, foreground=grijs).pack(anchor="w", pady=(14, 2))
    entry = ttk.Entry(f, textvariable=var, show="*" if geheim else "")
    entry.pack(fill="x")
    return entry

def groot_knop(f, tekst, commando):
    knop = ttk.Button(f, text=tekst, command=commando, style="Groot.Accent.TButton")
    knop.pack(fill="x", pady=(20, 0))
    return knop

def terug_knop(f, commando):
    ttk.Button(f, text="Terug", command=commando, style="Toolbutton").pack(pady=(6, 0))

def wifi_naam_ophalen(): #huidige wifi alvast invullen, scheelt typen
    try:
        if os.name == "nt":
            uitvoer = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, errors="ignore", timeout=3, creationflags=subprocess.CREATE_NO_WINDOW).stdout
            for regel in uitvoer.splitlines():
                regel = regel.strip()
                if regel.startswith("SSID") and not regel.startswith("BSSID"):
                    return regel.split(":", 1)[1].strip()
        else:
            uitvoer = subprocess.run(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"], capture_output=True, text=True, errors="ignore", timeout=3).stdout
            for regel in uitvoer.splitlines():
                if regel.startswith("yes:"):
                    return regel[4:].replace("\\:", ":")
    except (OSError, subprocess.SubprocessError, IndexError):
        pass #geen wifi info, dan typt de gebruiker het zelf maar
    return ""

#start: hub of pico
def scherm_start():
    f = nieuw_scherm()
    kop(f, "AEGIS onboarding" + (" - " + ingelogd_als if ingelogd_als else ""), "Wat wil je koppelen?")
    rij = ttk.Frame(f)
    rij.pack(fill="x", pady=(18, 0))
    rij.columnconfigure(0, weight=1, uniform="keuze")
    rij.columnconfigure(1, weight=1, uniform="keuze")
    ttk.Button(rij, text="DMZ hub\nverzamelt de sensordata", image=dmz_foto or "", compound="top", command=kies_hub).grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    ttk.Button(rij, text="Pico sensor\nmeet beweging en licht", image=pico_foto or "", compound="top", command=kies_pico).grid(row=0, column=1, sticky="nsew", padx=(6, 0))

def kies_hub():
    reset_hub()
    reset_pico()
    if not wifi_ssid.get():
        wifi_ssid.set(wifi_naam_ophalen())
    scherm_hub()

def kies_pico():
    reset_hub()
    reset_pico()
    if not wifi_ssid.get():
        wifi_ssid.set(wifi_naam_ophalen())
    hubs_ophalen()

#hub
def scherm_hub():
    f = nieuw_scherm()
    kop(f, "DMZ hub", "Hub en Pico koppelen", "De hub wordt aangemaakt en de Pico krijgt via bluetooth je wifi.")
    hub_entry = veld(f, "Naam van de hub", hub_naam_var)
    sensor_entry = veld(f, "Naam van de Pico", sensor_naam_var)
    ssid_entry = veld(f, "Wifi naam", wifi_ssid)
    ww_entry = veld(f, "Wachtwoord", wifi_wachtwoord, geheim=True)
    ttk.Label(f, text="De Pico kan alleen 2,4 GHz wifi en moet in setup mode staan.", foreground=grijs, font=("Segoe UI", 8)).pack(anchor="w", pady=(6, 0))
    hub_entry.bind("<Return>", lambda e: sensor_entry.focus_set())
    sensor_entry.bind("<Return>", lambda e: ssid_entry.focus_set())
    ssid_entry.bind("<Return>", lambda e: ww_entry.focus_set())
    ww_entry.bind("<Return>", lambda e: hub_starten())
    groot_knop(f, "Start", hub_starten)
    terug_knop(f, scherm_start)
    hub_entry.focus_set()
    hub_entry.select_range(0, "end")

def hub_starten(): #ook voor de opnieuw knop, hub en config blijven bewaard
    global bezig
    if bezig:
        return
    hub_naam_var.set(hub_naam_var.get().strip() or hub_naam)
    sensor_naam_var.set(sensor_naam_var.get().strip() or sensor_naam)
    if not wifi_ssid.get().strip() or not wifi_wachtwoord.get():
        messagebox.showwarning("mis", "vul je wifi naam en wachtwoord in", parent=win)
        return
    bezig = True
    scherm_bezig("DMZ hub", "Hub en Pico koppelen", "Hub aanmaken, DMZ-config sturen en de Pico via bluetooth koppelen. Dit kan een paar seconden duren.")
    threading.Thread(target=hub_werk, args=(sensor_naam_var.get(), hub_naam_var.get(), wifi_ssid.get(), wifi_wachtwoord.get()), daemon=True).start()

def status_zet(tekst):
    if status_label is not None: #anders is het scherm al weg
        status_label.configure(text=tekst)

def hub_werk(naam, gekozen_hub_naam, ssid, wachtwoord):
    global hub, config, provision_klaar, hub_verzonden, dmz_broker
    try:
        if hub is None: #maar 1 keer registreren, anders heb je straks 2 hubs
            hub = mitm.register_hub()
            namen.bewaar_hub(hub["gateway_id"], gekozen_hub_naam)
        if config is None:
            config = onboarding.maak_dmz_config(hub["token"], naam) #mqtt gegevens van de pi blijven daar, de dmz vult ze zelf aan
        if not provision_klaar:
            onboarding.provision_pico(hub["token"], config["apparaat"])
            provision_klaar = True
        if not hub_verzonden: #niet nog een keer sturen als alleen de pico-stap opnieuw moet
            dmz = None
            try:
                dmz = onboarding.zoek_dmz_netwerk() #udp broadcast
            except OSError: #netwerk zoeken lukt niet, bluetooth dan maar
                pass
            if dmz:
                dmz_broker = dmz.get("broker") #de app weet waar de dmz is, dat geven we straks aan de pico
                try:
                    onboarding.stuur_dmz_config(dmz, config)
                except OSError:
                    onboarding.stuur_dmz_config_ble(config) #netwerk lukte niet, dan maar bluetooth
            else:
                onboarding.stuur_dmz_config_ble(config) #niet gevonden op het netwerk, dus bluetooth
            hub_verzonden = True
        elif dmz_broker is None: #nog geen broker bekend, misschien is de dmz er inmiddels wel
            try:
                dmz = onboarding.zoek_dmz_netwerk()
            except OSError:
                dmz = None
            if dmz:
                dmz_broker = dmz.get("broker")
        win.after(0, status_zet, "Pico koppelen: wifi- en dmz-gegevens via bluetooth sturen. Dit kan een paar seconden duren.")
        ip = onboarding.onboard_pico(pico_ble_naam, ssid, wachtwoord, broker=dmz_broker)
        win.after(0, hub_klaar, ip)
    except Exception as e: #alles vangen, anders staat het balkje eeuwig te draaien
        win.after(0, hub_fout, str(e))

def hub_klaar(ip):
    global bezig, pico_gekoppeld
    bezig = False
    pico_gekoppeld = True
    wifi_wachtwoord.set("") #wachtwoord uit het venster
    scherm_klaar("AEGIS gekoppeld", "Hub en Pico zijn gekoppeld. De Pico zit op je wifi, ip " + ip + ". De DMZ herstart zelf, dat duurt even.")

def hub_fout(tekst):
    global bezig
    bezig = False
    toon_fout(tekst, hub_starten, hub_terug)

def hub_terug(): #vanaf het foutscherm
    if hub and not hub_verzonden:
        if not messagebox.askyesno("hubtoken", token_kwijt, parent=win):
            return
    elif hub and not pico_gekoppeld:
        if not messagebox.askyesno("pico", pico_nog_niet, parent=win):
            return
    reset_hub()
    scherm_start()

#pico
def hubs_ophalen(): #eerst kijken welke hubs de gebruiker heeft
    global bezig
    if bezig:
        return
    bezig = True
    scherm_bezig("Pico sensor", "Pico koppelen", "Hubs ophalen. Dit duurt een paar seconden.")
    threading.Thread(target=hubs_werk, daemon=True).start()

def hubs_werk():
    try:
        data = mitm.get_inventory()
        win.after(0, hubs_klaar, data)
    except Exception as e: #zelfde als bij de hub, alles vangen
        win.after(0, hubs_fout, str(e))

def hubs_klaar(data):
    global bezig, pico_hubs
    bezig = False
    pico_hubs = [gateway for gateway in data.get("gateways", []) if isinstance(gateway, dict) and gateway.get("gateway_id")]
    if not pico_hubs:
        scherm_geen_hub()
        return
    scherm_pico()

def hubs_fout(tekst):
    global bezig
    bezig = False
    toon_fout(tekst, hubs_ophalen, scherm_start)

def scherm_geen_hub():
    f = nieuw_scherm()
    kop(f, "Pico sensor", "Nog geen hub", "Maak eerst een DMZ hub aan. Daarna kan de Pico aan die hub gekoppeld worden.")
    terug_knop(f, scherm_start)

def scherm_pico():
    global pico_hub_box
    f = nieuw_scherm()
    kop(f, "Pico sensor", "Pico koppelen", "Kies je hub, controleer de naam van de Pico en vul je wifi in.")
    ttk.Label(f, text="Hub", foreground=grijs).pack(anchor="w", pady=(14, 2))
    hub_namen = [namen.hub_naam(hub["gateway_id"]) or hub["gateway_id"] for hub in pico_hubs]
    pico_hub_box = ttk.Combobox(f, state="readonly", values=hub_namen)
    pico_hub_box.current(0)
    pico_hub_box.bind("<<ComboboxSelected>>", pico_hub_gekozen)
    pico_hub_box.pack(fill="x")
    pico_hub_gekozen() #bestaande Pico-naam van de hub vast invullen
    pico_entry = veld(f, "Naam van de Pico", sensor_naam_var)
    ssid_entry = veld(f, "Wifi naam", wifi_ssid)
    ww_entry = veld(f, "Wachtwoord", wifi_wachtwoord, geheim=True)
    pico_entry.bind("<Return>", lambda e: ssid_entry.focus_set())
    ssid_entry.bind("<Return>", lambda e: ww_entry.focus_set())
    ww_entry.bind("<Return>", lambda e: pico_starten())
    ttk.Label(f, text="De Pico kan alleen 2,4 GHz wifi en moet in setup mode staan.", foreground=grijs, font=("Segoe UI", 8)).pack(anchor="w", pady=(6, 0))
    groot_knop(f, "Verbinden", pico_starten)
    terug_knop(f, scherm_start)
    if wifi_ssid.get():
        ww_entry.focus_set()
    else:
        ssid_entry.focus_set()

def pico_hub_gekozen(event=None):
    if pico_hub_box is None:
        return
    index = pico_hub_box.current()
    if 0 <= index < len(pico_hubs):
        devices = [device for device in pico_hubs[index].get("devices", []) if isinstance(device, dict) and device.get("name")]
        sensor_naam_var.set(devices[0]["name"] if devices else sensor_naam) #anders maakt de dmz er een andere naam van

def pico_starten(): #ook voor de opnieuw knop
    global bezig, pico_gateway, pico_geregistreerd
    if bezig:
        return
    sensor_naam_var.set(sensor_naam_var.get().strip() or sensor_naam)
    if not pico_gateway:
        index = pico_hub_box.current() if pico_hub_box is not None else -1
        if 0 <= index < len(pico_hubs):
            pico_gateway = pico_hubs[index]["gateway_id"]
    if not pico_gateway:
        messagebox.showwarning("mis", "kies een hub", parent=win)
        return
    if not wifi_ssid.get().strip() or not wifi_wachtwoord.get():
        messagebox.showwarning("mis", "vul je wifi naam en wachtwoord in", parent=win)
        return
    if not pico_geregistreerd: #bestaande pico alleen wifi sturen, nieuwe pico eerst registreren
        gekozen_hub = next((hub for hub in pico_hubs if hub.get("gateway_id") == pico_gateway), None)
        if gekozen_hub and any(device.get("name") == sensor_naam_var.get() for device in gekozen_hub.get("devices", []) if isinstance(device, dict)):
            pico_geregistreerd = True
    bezig = True
    scherm_bezig("Pico sensor", "Pico koppelen", "Pico registreren op MITM en de wifi- en dmz-gegevens via bluetooth sturen. Dit kan een paar seconden duren.")
    threading.Thread(target=pico_werk, args=(mitm.user_token, sensor_naam_var.get(), pico_gateway, wifi_ssid.get(), wifi_wachtwoord.get()), daemon=True).start()

def pico_werk(token, naam, gateway_id, ssid, wachtwoord):
    global pico_geregistreerd
    try:
        if not pico_geregistreerd: #retry niet nog een keer registreren
            onboarding.provision_pico(token, naam, gateway_id)
            pico_geregistreerd = True
        broker = None
        try:
            dmz = onboarding.zoek_dmz_netwerk() #de app zoekt de dmz, de broker-login gaat via ble naar de pico
        except OSError:
            dmz = None
        if dmz:
            broker = dmz.get("broker")
        ip = onboarding.onboard_pico(pico_ble_naam, ssid, wachtwoord, broker=broker)
        win.after(0, pico_klaar, ip)
    except Exception as e: #zelfde als bij de hub, alles vangen
        win.after(0, pico_fout, str(e))

def pico_klaar(ip):
    global bezig, pico_gekoppeld
    bezig = False
    pico_gekoppeld = True
    wifi_wachtwoord.set("") #wachtwoord uit het venster
    scherm_klaar("Pico gekoppeld", "De Pico is geregistreerd en zit op je wifi, ip " + ip)

def pico_fout(tekst):
    global bezig
    bezig = False
    toon_fout(tekst, pico_starten, pico_terug)

def pico_terug():
    if pico_geregistreerd and not pico_gekoppeld:
        if not messagebox.askyesno("pico", pico_geen_wifi, parent=win):
            return
        reset_pico()
        scherm_start()
        return
    reset_pico()
    if pico_hubs:
        scherm_pico()
    else:
        scherm_start()

#schermen die hub en pico delen
def scherm_bezig(kicker, titel, tekst):
    global status_label, balk, onder_frame
    f = nieuw_scherm()
    kop(f, kicker, titel)
    status_label = ttk.Label(f, text=tekst, foreground=grijs, wraplength=400, justify="left")
    status_label.pack(anchor="w", pady=(16, 0))
    balk = ttk.Progressbar(f, mode="indeterminate")
    balk.pack(fill="x", pady=(10, 0))
    balk.start(15)
    onder_frame = ttk.Frame(f) #hier komen de knoppen als het misgaat
    onder_frame.pack(fill="x")

def toon_fout(tekst, opnieuw, terug):
    if balk is None:
        return #scherm is al weg
    balk.stop()
    balk.pack_forget()
    status_label.configure(text=tekst, foreground=rood)
    groot_knop(onder_frame, "Opnieuw proberen", opnieuw)
    terug_knop(onder_frame, terug)

def scherm_klaar(titel, tekst):
    f = nieuw_scherm()
    kop(f, "Klaar", titel, tekst)
    ttk.Label(f, text="✔", font=("Segoe UI", 40), foreground=groen).pack(pady=(8, 0))
    groot_knop(f, "Klaar", klaar_klik)

def klaar_klik():
    reset_hub()
    reset_pico()
    scherm_start()

#resetten en sluiten
def reset_hub():
    global hub, config, provision_klaar, hub_verzonden, pico_gekoppeld, dmz_broker
    hub = None
    config = None
    provision_klaar = False
    hub_verzonden = False
    pico_gekoppeld = False
    dmz_broker = None

def reset_pico():
    global pico_gateway, pico_geregistreerd, pico_gekoppeld
    pico_gateway = ""
    pico_geregistreerd = False
    pico_gekoppeld = False

def sluit_reden(): #main.py vraagt dit voordat die zelf dichtgaat
    if bezig:
        return "wacht tot de onboarding klaar is"
    if hub and not hub_verzonden:
        return "stuur eerst de config naar de DMZ, anders ben je het hubtoken kwijt"
    if hub and not pico_gekoppeld:
        return "rond de onboarding af of ga terug, de Pico is nog niet gekoppeld"
    if pico_geregistreerd and not pico_gekoppeld:
        return "rond de onboarding af of ga terug, de Pico heeft nog geen wifi"
    return ""

def sluiten():
    if bezig:
        messagebox.showwarning("bezig", "wacht tot de onboarding klaar is", parent=win)
        return
    if hub and not hub_verzonden:
        if not messagebox.askyesno("hubtoken", token_kwijt, parent=win):
            return
    elif hub and not pico_gekoppeld:
        if not messagebox.askyesno("pico", pico_nog_niet, parent=win):
            return
    elif pico_geregistreerd and not pico_gekoppeld:
        if not messagebox.askyesno("pico", pico_geen_wifi, parent=win):
            return
    win.destroy()

#main
def open_onboarding(parent, gebruikersnaam=""):
    global win, frame, ingelogd_als, hub_naam_var, sensor_naam_var, wifi_ssid, wifi_wachtwoord, bezig, dmz_foto, pico_foto, pico_hubs, pico_hub_box
    win = tk.Toplevel(parent)
    win.withdraw()
    frame = None
    stijl_laden()
    win.title("AEGIS Onboarding")
    win.resizable(False, False)
    win.minsize(460, 120)
    if os.name == "nt" and os.path.exists(ico_bestand):
        try:
            win.iconbitmap(ico_bestand)
        except tk.TclError:
            pass #icoon kapot, kan me niks schelen

    dmz_foto = foto_laden(dmz_afbeelding, (130, 90))
    pico_foto = foto_laden(pico_afbeelding, (130, 90))
    hub_naam_var = tk.StringVar(value=hub_naam)
    sensor_naam_var = tk.StringVar(value=sensor_naam)
    wifi_ssid = tk.StringVar()
    wifi_wachtwoord = tk.StringVar()
    ingelogd_als = gebruikersnaam
    bezig = False
    reset_hub()
    reset_pico()
    pico_hubs = []
    pico_hub_box = None

    x = parent.winfo_rootx() + 60
    y = parent.winfo_rooty() + 40
    win.geometry("+" + str(max(x, 0)) + "+" + str(max(y, 0))) #alleen positie, de grootte regelt tk zelf
    win.protocol("WM_DELETE_WINDOW", sluiten)
    win.sluit_reden = sluit_reden

    scherm_start()
    win.deiconify()
    return win

if __name__ == "__main__":
    print("start via main.py, daar zit de login")
