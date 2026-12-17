#ballz
#V3.1.0 onboarding als wizard: hub via ethernet (of bluetooth), daarna vragen of de pico er ook bij moet. pico: dichtbij, wifi, de rest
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
sensor_naam = "AEGIS Pico" #zo heet de sensor in AEGIS, de dmz-config krijgt deze naam mee dus hij moet er al zijn bij de hub
pico_ble_naam = "PICO_setup_ble" #zo adverteert de pico in setup mode
hub_stappen = ["Hub aanmaken", "Hub zoeken", "Instellingen sturen"]
pico_stappen = ["Pico zoeken", "Wifi sturen"]
token_kwijt = "De hub is aangemaakt, maar de config is nog niet naar de DMZ gestuurd.\nHet hubtoken kan je daarna niet meer terughalen. Toch doorgaan?"
pico_geen_wifi = "De Pico staat al geregistreerd op MITM, maar heeft nog geen wifi.\nToch stoppen?"

accent = "#007fff"
grijs = "#667586"
rood = "#b42318"
groen = "#2e9e6b"
font_kicker = ("Segoe UI", 8, "bold")
font_titel = ("Segoe UI", 18, "bold")
font_stap = ("Segoe UI", 11)
tekens = {"wacht": "[ ]", "bezig": "[>]", "ok": "[v]", "fout": "[x]"}
kleuren = {"wacht": grijs, "bezig": accent, "ok": groen, "fout": rood}

win = None
frame = None
ingelogd_als = ""
bezig = False #thread loopt nog, dan mag het venster niet dicht
hub = None #wat mitm teruggeeft, het token zie je maar 1 keer
config = None
hub_verzonden = False
dmz_broker = None #ip + mqtt-login van de dmz, gaat via ble naar de pico

#pico flow, werkt na de hub (hub is dan gezet) of los (dan kiest de gebruiker een hub)
pico_hubs = [] #gateways van de gebruiker
pico_gateway = "" #gekozen gateway_id
pico_geregistreerd = False #device en sensoren staan al op MITM
pico_gekoppeld = False
pico_later = False #gebruiker koos bij de vraag voor later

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
stap_labels = []
stap_status = []
stap_namen = []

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
    global frame, status_label, balk, onder_frame, stap_labels, stap_status
    if frame is not None:
        frame.destroy()
    status_label = None
    balk = None
    onder_frame = None
    stap_labels = []
    stap_status = []
    frame = ttk.Frame(win, padding=(28, 24, 28, 18))
    frame.pack(fill="both", expand=True)
    return frame

def stap_kop(naam, nummer, totaal): #"1 van 3" uit de wireframes
    return naam + " - stap " + str(nummer) + " van " + str(totaal)

def kop(f, kicker, titel, tekst=""):
    ttk.Label(f, text=kicker, foreground=accent, font=font_kicker).pack(anchor="w")
    ttk.Label(f, text=titel, font=font_titel).pack(anchor="w", pady=(2, 0))
    if tekst:
        ttk.Label(f, text=tekst, foreground=grijs, wraplength=400, justify="left").pack(anchor="w", pady=(4, 0))

def veld(f, label, var, actie=None, geheim=False): #enter = actie, of naar het volgende veld
    ttk.Label(f, text=label, foreground=grijs).pack(anchor="w", pady=(14, 2))
    entry = ttk.Entry(f, textvariable=var, show="*" if geheim else "")
    entry.pack(fill="x")
    entry.bind("<Return>", lambda e: actie() if actie else entry.tk_focusNext().focus_set())
    return entry

def groot_knop(f, tekst, commando):
    knop = ttk.Button(f, text=tekst, command=commando, style="Groot.Accent.TButton")
    knop.pack(fill="x", pady=(20, 0))
    return knop

def kleine_knop(f, tekst, commando): #tweede keuze onder de grote knop
    ttk.Button(f, text=tekst, command=commando).pack(fill="x", pady=(8, 0))

def terug_knop(f, commando):
    ttk.Button(f, text="Terug", command=commando, style="Toolbutton").pack(pady=(6, 0))

def plaatje_tonen(f, foto):
    if foto:
        ttk.Label(f, image=foto).pack(pady=(14, 0))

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
    scherm_hub()

def kies_pico():
    reset_hub()
    reset_pico()
    hubs_ophalen()

#hub, stap 1: aansluiten
def scherm_hub():
    f = nieuw_scherm()
    kop(f, stap_kop("DMZ hub", 1, 2), "Stel je hub in", "Sluit de Pi aan op ethernet en stroom en laat hem aan staan.")
    plaatje_tonen(f, dmz_foto)
    hub_entry = veld(f, "Naam van de hub", hub_naam_var)
    veld(f, "Naam van de Pico (bijv. Hal sensor)", sensor_naam_var, lambda: hub_starten("ethernet"))
    groot_knop(f, "Verbind via ethernet", lambda: hub_starten("ethernet"))
    kleine_knop(f, "Geen ethernet? Gebruik bluetooth", lambda: hub_starten("bluetooth"))
    terug_knop(f, scherm_start)
    hub_entry.focus_set()
    hub_entry.select_range(0, "end")

#hub, stap 2: zoeken en config sturen
def hub_starten(modus): #ook voor de opnieuw knop, hub en config blijven bewaard
    global bezig
    if bezig:
        return
    hub_naam_var.set(hub_naam_var.get().strip() or hub_naam)
    sensor_naam_var.set(sensor_naam_var.get().strip() or sensor_naam)
    if len(sensor_naam_var.get()) > 128: #limiet van de mitm server
        messagebox.showwarning("mis", "de naam van de Pico is te lang (max 128 tekens)", parent=win)
        return
    bezig = True
    if modus == "ethernet":
        tekst = "De hub zoeken op je netwerk. Dit duurt een paar seconden."
    else:
        tekst = "De hub zoeken via bluetooth. Houd hem dichtbij."
    scherm_bezig(stap_kop("DMZ hub", 2, 2), "Hub klaarmaken", tekst, hub_stappen)
    threading.Thread(target=hub_werk, args=(modus, hub_naam_var.get(), sensor_naam_var.get()), daemon=True).start()

def status_zet(tekst):
    if status_label is not None: #anders is het scherm al weg
        status_label.configure(text=tekst)

def stap_zet(i, status):
    if i >= len(stap_labels):
        return #scherm is al weg
    stap_status[i] = status
    stap_labels[i].configure(text=tekens[status] + "   " + stap_namen[i], foreground=kleuren[status])

def hub_werk(modus, gekozen_hub_naam, naam):
    global hub, config, hub_verzonden, dmz_broker, pico_geregistreerd
    try:
        win.after(0, stap_zet, 0, "bezig")
        if hub is None: #maar 1 keer registreren, anders heb je straks 2 hubs
            hub = mitm.register_hub()
            namen.bewaar_hub(hub["gateway_id"], gekozen_hub_naam)
        if config is None:
            config = onboarding.maak_dmz_config(hub["token"], naam) #mqtt gegevens van de pi blijven daar, de dmz vult ze zelf aan
        if not pico_geregistreerd:
            onboarding.provision_pico(hub["token"], config["apparaat"])
            pico_geregistreerd = True
        win.after(0, stap_zet, 0, "ok")

        win.after(0, stap_zet, 1, "bezig")
        if modus == "ethernet":
            dmz = onboarding.zoek_dmz_netwerk() #udp broadcast
            if not dmz:
                raise OSError("Hub niet gevonden op je netwerk. Zit de ethernetkabel erin en staat de Pi aan?")
            dmz_broker = dmz.get("broker") #de app weet waar de dmz is, dat geven we straks aan de pico
            win.after(0, stap_zet, 1, "ok")
            win.after(0, stap_zet, 2, "bezig")
            onboarding.stuur_dmz_config(dmz, config)
        else:
            onboarding.stuur_dmz_config_ble(config) #zoekt en stuurt in 1 keer
            win.after(0, stap_zet, 1, "ok")
            win.after(0, stap_zet, 2, "bezig")
        win.after(0, stap_zet, 2, "ok")
        hub_verzonden = True
        win.after(0, hub_klaar)
    except Exception as e: #alles vangen, anders staat het balkje eeuwig te draaien
        win.after(0, hub_fout, str(e), modus)

def hub_klaar():
    global bezig
    bezig = False
    scherm_pico_vraag()

def hub_fout(tekst, modus):
    global bezig
    bezig = False
    andere = "bluetooth" if modus == "ethernet" else "ethernet"
    toon_fout(tekst, lambda: hub_starten(modus), hub_terug, ("Gebruik " + andere, lambda: hub_starten(andere)))

def hub_terug(): #vanaf het foutscherm
    if not mag_weg():
        return
    nog_geen_hub = hub is None #dan blijven de namen staan
    reset_hub()
    reset_pico()
    if nog_geen_hub:
        scherm_hub()
    else:
        scherm_start()

#na de hub: wil je de pico ook?
def scherm_pico_vraag():
    f = nieuw_scherm()
    kop(f, stap_kop("DMZ hub", 2, 2), "Hub gekoppeld", "De DMZ herstart zelf, dat duurt even. Wil je nu ook je Pico sensor instellen?")
    plaatje_tonen(f, pico_foto)
    groot_knop(f, "Pico instellen", pico_via_hub)
    ttk.Button(f, text="Later", command=pico_later_klik, style="Toolbutton").pack(pady=(6, 0))

def pico_via_hub(): #de pico hoort bij de hub die we net gekoppeld hebben
    global pico_gateway
    pico_gateway = hub["gateway_id"]
    scherm_pico_dichtbij()

def pico_later_klik():
    global pico_later
    pico_later = True
    scherm_start()

#pico, stap 1: dichtbij
def hubs_ophalen(): #losse pico flow: eerst kijken welke hubs de gebruiker heeft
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
    scherm_pico_dichtbij()

def hubs_fout(tekst):
    global bezig
    bezig = False
    toon_fout(tekst, hubs_ophalen, scherm_start)

def scherm_geen_hub():
    f = nieuw_scherm()
    kop(f, "Pico sensor", "Nog geen hub", "Maak eerst een DMZ hub aan. Daarna kan de Pico aan die hub gekoppeld worden.")
    terug_knop(f, scherm_start)

def scherm_pico_dichtbij():
    f = nieuw_scherm()
    kop(f, stap_kop("Pico sensor", 1, 3), "Maak je Pico klaar", "Leg de Pico dichtbij je laptop en zet hem in setup mode. Ze praten met elkaar via bluetooth.")
    plaatje_tonen(f, pico_foto)
    groot_knop(f, "Verder", scherm_pico_wifi)
    terug_knop(f, pico_start_terug)

def pico_start_terug():
    if hub is not None and hub_verzonden: #we komen van de hub, dan terug naar de vraag
        scherm_pico_vraag()
    elif mag_weg():
        scherm_start()

#pico, stap 2: wifi
def scherm_pico_wifi():
    if not wifi_ssid.get():
        wifi_ssid.set(wifi_naam_ophalen())
    f = nieuw_scherm()
    kop(f, stap_kop("Pico sensor", 2, 3), "Vul je wifi in", "Gebruik het netwerk van je hub.")
    ssid_entry = veld(f, "Wifi naam", wifi_ssid)
    ww_entry = veld(f, "Wachtwoord", wifi_wachtwoord, pico_wifi_verder, geheim=True)
    ttk.Checkbutton(f, text="Toon wachtwoord", command=lambda: ww_entry.configure(show="" if ww_entry.cget("show") else "*")).pack(anchor="w", pady=(8, 0))
    ttk.Label(f, text="De Pico kan alleen 2,4 GHz wifi.", foreground=grijs, font=("Segoe UI", 8)).pack(anchor="w", pady=(6, 0))
    groot_knop(f, "Verbinden" if hub is not None else "Verder", pico_wifi_verder)
    terug_knop(f, scherm_pico_dichtbij)
    (ww_entry if wifi_ssid.get() else ssid_entry).focus_set()

def pico_wifi_verder():
    if not wifi_ssid.get().strip() or not wifi_wachtwoord.get():
        messagebox.showwarning("mis", "vul je wifi naam en wachtwoord in", parent=win)
        return
    if hub is not None: #na de hub weten we de naam en de hub al, dus direct verbinden
        pico_starten()
    else:
        scherm_pico_rest()

#pico, stap 3: de rest (alleen bij een losse pico)
def scherm_pico_rest():
    global pico_hub_box
    f = nieuw_scherm()
    kop(f, stap_kop("Pico sensor", 3, 3), "Waar staat de sensor?", "Kies je hub en geef de Pico een naam.")
    ttk.Label(f, text="Hub", foreground=grijs).pack(anchor="w", pady=(14, 2))
    hub_namen = [namen.hub_naam(gateway["gateway_id"]) or gateway["gateway_id"] for gateway in pico_hubs]
    pico_hub_box = ttk.Combobox(f, state="readonly", values=hub_namen)
    pico_hub_box.current(0)
    pico_hub_box.bind("<<ComboboxSelected>>", pico_hub_gekozen)
    pico_hub_box.pack(fill="x")
    pico_hub_gekozen() #bestaande Pico-naam van de hub vast invullen
    pico_entry = veld(f, "Naam van de Pico", sensor_naam_var, pico_rest_verder)
    groot_knop(f, "Verbinden", pico_rest_verder)
    terug_knop(f, scherm_pico_wifi)
    pico_entry.focus_set()
    pico_entry.select_range(0, "end")

def pico_hub_gekozen(event=None):
    if pico_hub_box is None:
        return
    index = pico_hub_box.current()
    if 0 <= index < len(pico_hubs):
        devices = [device for device in pico_hubs[index].get("devices", []) if isinstance(device, dict) and device.get("name")]
        sensor_naam_var.set(devices[0]["name"] if devices else sensor_naam) #anders maakt de dmz er een andere naam van

def pico_rest_verder():
    global pico_gateway
    index = pico_hub_box.current() if pico_hub_box is not None else -1
    if not 0 <= index < len(pico_hubs):
        messagebox.showwarning("mis", "kies een hub", parent=win)
        return
    pico_gateway = pico_hubs[index]["gateway_id"]
    pico_starten()

#pico, verbinden
def pico_starten(): #ook voor de opnieuw knop
    global bezig, pico_geregistreerd
    if bezig:
        return
    sensor_naam_var.set(sensor_naam_var.get().strip() or sensor_naam)
    if not pico_geregistreerd: #bestaande pico alleen wifi sturen, nieuwe pico eerst registreren
        gekozen_hub = next((gateway for gateway in pico_hubs if gateway.get("gateway_id") == pico_gateway), None)
        if gekozen_hub and any(device.get("name") == sensor_naam_var.get() for device in gekozen_hub.get("devices", []) if isinstance(device, dict)):
            pico_geregistreerd = True
    bezig = True
    scherm_bezig(stap_kop("Pico sensor", 3, 3), "Pico verbinden", "Houd de Pico dichtbij. Dit duurt een paar seconden.", pico_stappen)
    threading.Thread(target=pico_werk, args=(mitm.user_token, sensor_naam_var.get(), pico_gateway, wifi_ssid.get(), wifi_wachtwoord.get()), daemon=True).start()

def pico_log(tekst): #de driver praat, wij luisteren
    if "verbonden" in tekst:
        win.after(0, stap_zet, 0, "ok")
        win.after(0, stap_zet, 1, "bezig")

def pico_werk(token, naam, gateway_id, ssid, wachtwoord):
    global pico_geregistreerd, dmz_broker
    try:
        win.after(0, stap_zet, 0, "bezig")
        if not pico_geregistreerd: #retry niet nog een keer registreren
            onboarding.provision_pico(token, naam, gateway_id)
            pico_geregistreerd = True
        if dmz_broker is None: #na de hub kennen we de broker al, anders zoeken we de dmz nu
            try:
                dmz = onboarding.zoek_dmz_netwerk()
            except OSError:
                dmz = None
            if dmz:
                dmz_broker = dmz.get("broker")
        ip = onboarding.onboard_pico(pico_ble_naam, ssid, wachtwoord, broker=dmz_broker, log=pico_log)
        win.after(0, stap_zet, 1, "ok")
        win.after(0, pico_klaar, ip)
    except Exception as e: #zelfde als bij de hub, alles vangen
        win.after(0, pico_fout, str(e))

def pico_klaar(ip):
    global bezig, pico_gekoppeld
    bezig = False
    pico_gekoppeld = True
    wifi_wachtwoord.set("") #wachtwoord uit het venster
    if hub is not None:
        scherm_klaar("AEGIS gekoppeld", "Hub en Pico zijn gekoppeld. De Pico zit op je wifi, ip " + ip)
    else:
        scherm_klaar("Pico gekoppeld", "De Pico is geregistreerd en zit op je wifi, ip " + ip)

def pico_fout(tekst):
    global bezig
    bezig = False
    toon_fout(tekst, pico_starten, scherm_pico_wifi) #wifi gegevens blijven staan

#schermen die hub en pico delen
def scherm_bezig(kicker, titel, tekst, namen_lijst=()):
    global status_label, balk, onder_frame, stap_namen
    f = nieuw_scherm()
    kop(f, kicker, titel)
    stap_namen = list(namen_lijst)
    for i in range(len(stap_namen)):
        stap_labels.append(ttk.Label(f, font=font_stap))
        stap_labels[i].pack(anchor="w", pady=(12, 0))
        stap_status.append("wacht")
        stap_zet(i, "wacht")
    status_label = ttk.Label(f, text=tekst, foreground=grijs, wraplength=400, justify="left")
    status_label.pack(anchor="w", pady=(16, 0))
    balk = ttk.Progressbar(f, mode="indeterminate")
    balk.pack(fill="x", pady=(10, 0))
    balk.start(15)
    onder_frame = ttk.Frame(f) #hier komen de knoppen als het misgaat
    onder_frame.pack(fill="x")

def toon_fout(tekst, opnieuw, terug, extra=None): #extra = (tekst, commando), bijvoorbeeld bluetooth als reserve
    if balk is None:
        return #scherm is al weg
    balk.stop()
    balk.pack_forget()
    for i in range(len(stap_status)):
        if stap_status[i] == "bezig":
            stap_zet(i, "fout")
    status_label.configure(text=tekst, foreground=rood)
    groot_knop(onder_frame, "Opnieuw proberen", opnieuw)
    if extra:
        kleine_knop(onder_frame, extra[0], extra[1])
    terug_knop(onder_frame, terug)

def scherm_klaar(titel, tekst):
    f = nieuw_scherm()
    kop(f, "Klaar", titel, tekst)
    ttk.Label(f, text="OK", font=("Segoe UI", 28, "bold"), foreground=groen).pack(pady=(14, 0))
    groot_knop(f, "Klaar", klaar_klik)

def klaar_klik():
    reset_hub()
    reset_pico()
    scherm_start()

#resetten en sluiten
def reset_hub():
    global hub, config, hub_verzonden, dmz_broker
    hub = None
    config = None
    hub_verzonden = False
    dmz_broker = None

def reset_pico():
    global pico_gateway, pico_geregistreerd, pico_gekoppeld, pico_later
    pico_gateway = ""
    pico_geregistreerd = False
    pico_gekoppeld = False
    pico_later = False

def stop_vraag(): #waarom je niet zomaar weg mag, leeg = mag weg
    if hub and not hub_verzonden:
        return token_kwijt
    if pico_geregistreerd and not pico_gekoppeld and not pico_later:
        return pico_geen_wifi
    return ""

def mag_weg():
    vraag = stop_vraag()
    return not vraag or messagebox.askyesno("onboarding", vraag, parent=win)

def sluit_reden(): #main.py vraagt dit voordat die zelf dichtgaat
    if bezig:
        return "wacht tot de onboarding klaar is"
    if hub and not hub_verzonden:
        return "stuur eerst de config naar de DMZ, anders ben je het hubtoken kwijt"
    if pico_geregistreerd and not pico_gekoppeld and not pico_later:
        return "rond de onboarding af of ga terug, de Pico heeft nog geen wifi"
    return ""

def sluiten():
    if bezig:
        messagebox.showwarning("bezig", "wacht tot de onboarding klaar is", parent=win)
        return
    if mag_weg():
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
