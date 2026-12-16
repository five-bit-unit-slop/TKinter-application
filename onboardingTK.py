#ballz
#V2.0.0 onboarding helemaal opnieuw: 1 scherm per taak, geen classes meer. de oude 1400 regels zijn dood, rip
import os
import sys
import queue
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
thema_bestand = os.path.join(map_van_app, "azure.tcl")
ico_bestand = os.path.join(map_van_app, "aegis.ico")
dmz_afbeelding = os.path.join(map_van_app, "assets", "onboarding", "DMZ.png")
pico_afbeelding = os.path.join(map_van_app, "assets", "onboarding", "PICO.png")
deploy_afbeelding = os.path.join(map_van_app, "assets", "onboarding", "deploy_ok.gif") #van istmanagement.com, checkmark animatie

token_kwijt = "De hub is aangemaakt, maar de config is nog niet naar de DMZ gestuurd.\nHet hubtoken kan je daarna niet meer terughalen. Toch doorgaan?"
pico_ble_naam = "PICO_setup_ble" #zo adverteert de pico in setup mode
hub_naam = "DMZ hub" #lokale weergavenaam, de server kent alleen gateway_id
sensor_naam = "AEGIS Pico" #zo heet de sensor in AEGIS, de hub setup maakt hem meteen mee aan
hub_stappen = ["Hub aanmaken", "Hub zoeken", "Instellingen sturen"]
pico_stappen = ["Pico zoeken", "Wifi sturen"]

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
poll_id = None
berichten = queue.Queue() #threads praten hier in, de poll haalt eruit
ingelogd_als = ""

#tk variabelen, worden in open_onboarding gemaakt want ze hebben een venster nodig
hub_naam_var = None
sensor_naam_var = None
wifi_ssid = None
wifi_wachtwoord = None
toon_var = None
mitm_gebruiker = None
mitm_wachtwoord = None

dmz_foto = None
pico_foto = None
gif_frames = [] #(plaatje, duur)

#per scherm, wordt gereset in nieuw_scherm()
stap_labels = []
stap_status = []
stap_namen = []
detail_label = None
balk = None
onder_frame = None
login_knop = None
login_fout = None

#hub status
hub = None #wat mitm teruggeeft, het token zie je maar 1 keer
config = None
provision_klaar = False
hub_bezig = False
hub_verzonden = False

#pico status
pico_bezig = False
login_bezig = False


#functions
def thema_laden():
    if "azure-light" not in win.tk.eval("ttk::style theme names").split(): #main.py doet dit al, los starten niet
        win.tk.call("source", thema_bestand)
        win.tk.call("set_theme", "light")
    stijl = ttk.Style(win)
    stijl.configure("Groot.Accent.TButton", foreground="#ffffff", font=("Segoe UI", 11, "bold"), padding=(12, 10)) #eigen stijl, anders verandert de knop in main.py ook
    stijl.map("Groot.Accent.TButton", foreground=[("disabled", "#cfe6ff"), ("!disabled", "#ffffff")])

def foto_laden(bestand, formaat):
    try:
        plaatje = Image.open(bestand).convert("RGBA")
        plaatje = plaatje.crop(plaatje.getbbox()) #transparante rand eraf, anders is ie piepklein
        plaatje.thumbnail(formaat, Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(plaatje, master=win)
    except OSError:
        return None #geen plaatje, dan maar zonder

def nieuw_scherm():
    global frame, stap_labels, stap_status, detail_label, balk, onder_frame
    if frame is not None:
        frame.destroy()
    stap_labels = []
    stap_status = []
    detail_label = None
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

#login, alleen als onboarding los gestart wordt
def scherm_login():
    global login_knop, login_fout
    f = nieuw_scherm()
    kop(f, "AEGIS onboarding", "Eerst even inloggen", "Gebruik je MITM-account.")
    gebruiker_entry = veld(f, "Gebruikersnaam", mitm_gebruiker)
    ww_entry = veld(f, "Wachtwoord", mitm_wachtwoord, geheim=True)
    ww_entry.bind("<Return>", lambda e: inloggen())
    gebruiker_entry.bind("<Return>", lambda e: ww_entry.focus_set())
    login_fout = ttk.Label(f, text="", foreground=rood, wraplength=400, justify="left")
    login_fout.pack(anchor="w", pady=(8, 0))
    login_knop = groot_knop(f, "Inloggen", inloggen)
    if mitm_gebruiker.get().strip():
        ww_entry.focus_set()
    else:
        gebruiker_entry.focus_set()

def inloggen():
    global login_bezig
    gebruiker = mitm_gebruiker.get().strip()
    wachtwoord = mitm_wachtwoord.get()
    if login_bezig:
        return
    if not gebruiker or not wachtwoord:
        login_fout.configure(text="Vul je gebruikersnaam en wachtwoord in.")
        return
    login_bezig = True
    login_knop.configure(text="Bezig...", state="disabled")
    login_fout.configure(text="")

    def login_werk():
        try:
            mitm.login(gebruiker, wachtwoord)
            berichten.put(("login_ok", "", ""))
        except ValueError as e: #foute gegevens
            berichten.put(("login_fout", str(e), "wis"))
        except OSError as e: #server of netwerk stuk
            berichten.put(("login_fout", str(e), ""))

    threading.Thread(target=login_werk, daemon=True).start()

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
    scherm_hub()

def kies_pico():
    if not wifi_ssid.get():
        wifi_ssid.set(wifi_naam_ophalen())
    scherm_pico()

#hub
def scherm_hub():
    f = nieuw_scherm()
    kop(f, "DMZ hub", "Hub koppelen", "De rest gaat vanzelf.")
    hub_entry = veld(f, "Naam van de hub", hub_naam_var)
    sensor_entry = veld(f, "Naam van de Pico", sensor_naam_var)
    sensor_entry.bind("<Return>", lambda e: hub_starten())
    hub_entry.bind("<Return>", lambda e: sensor_entry.focus_set())
    groot_knop(f, "Start", hub_starten)
    terug_knop(f, scherm_start)
    hub_entry.focus_set()
    hub_entry.select_range(0, "end")

def hub_starten():
    if not mitm.user_token: #token komt uit de login van main.py of dit venster
        messagebox.showwarning("login", "log eerst in", parent=win)
        scherm_login()
        return
    hub_naam_var.set(hub_naam_var.get().strip() or hub_naam)
    sensor_naam_var.set(sensor_naam_var.get().strip() or sensor_naam)
    hub_opnieuw()

def hub_opnieuw(): #ook voor de opnieuw knop, hub en config blijven bewaard
    global hub_bezig
    hub_bezig = True
    scherm_bezig("DMZ hub", "Hub koppelen", hub_stappen)
    threading.Thread(target=hub_werk, args=(sensor_naam_var.get(), hub_naam_var.get()), daemon=True).start()

def hub_werk(naam, gekozen_hub_naam):
    global hub, config, provision_klaar
    try:
        berichten.put(("stap", 0, "bezig"))
        if hub is None: #maar 1 keer registreren, anders heb je straks 2 hubs
            hub = mitm.register_hub()
            namen.bewaar_hub(hub["gateway_id"], gekozen_hub_naam)
        if config is None:
            config = onboarding.maak_dmz_config(hub["token"], naam) #mqtt gegevens van de pi blijven daar, de dmz vult ze zelf aan
        if not provision_klaar:
            onboarding.provision_pico(hub["token"], config["apparaat"])
            provision_klaar = True
        berichten.put(("stap", 0, "ok"))

        berichten.put(("stap", 1, "bezig"))
        dmz = None
        try:
            dmz = onboarding.zoek_dmz_netwerk() #udp broadcast
        except OSError: #netwerk zoeken lukt niet, bluetooth dan maar
            pass
        berichten.put(("stap", 1, "ok"))

        berichten.put(("stap", 2, "bezig"))
        verstuurd = False
        if dmz:
            berichten.put(("tekst", "Hub gevonden op je netwerk, instellingen sturen...", ""))
            try:
                onboarding.stuur_dmz_config(dmz, config)
                verstuurd = True
            except OSError:
                berichten.put(("tekst", "Sturen via het netwerk lukte niet, bluetooth proberen...", ""))
        else:
            berichten.put(("tekst", "Niet op je netwerk gevonden, bluetooth proberen...", ""))
        if not verstuurd:
            onboarding.stuur_dmz_config_ble(config)
        berichten.put(("stap", 2, "ok"))
        berichten.put(("hub_klaar", "", ""))
    except Exception as e: #alles vangen, anders staat het balkje eeuwig te draaien
        berichten.put(("hub_fout", str(e), ""))

def hub_terug(): #vanaf het foutscherm
    if hub and not hub_verzonden:
        if not messagebox.askyesno("hubtoken", token_kwijt, parent=win):
            return
    reset_hub()
    scherm_start()

#pico
def scherm_pico():
    f = nieuw_scherm()
    kop(f, "Pico sensor", "Pico koppelen", "Zet de Pico aan en leg hem dichtbij.")
    ssid_entry = veld(f, "Wifi naam", wifi_ssid)
    ww_entry = veld(f, "Wachtwoord", wifi_wachtwoord, geheim=True)
    ww_entry.bind("<Return>", lambda e: pico_starten())
    ssid_entry.bind("<Return>", lambda e: ww_entry.focus_set())
    toon_var.set(False)
    ttk.Checkbutton(f, text="Toon wachtwoord", variable=toon_var, command=lambda: ww_entry.configure(show="" if toon_var.get() else "*")).pack(anchor="w", pady=(8, 0))
    ttk.Label(f, text="De Pico kan alleen 2,4 GHz wifi.", foreground=grijs, font=("Segoe UI", 8)).pack(anchor="w", pady=(6, 0))
    groot_knop(f, "Verbinden", pico_starten)
    terug_knop(f, scherm_start)
    if wifi_ssid.get():
        ww_entry.focus_set()
    else:
        ssid_entry.focus_set()

def pico_starten():
    if not wifi_ssid.get().strip() or not wifi_wachtwoord.get():
        messagebox.showwarning("mis", "vul je wifi naam en wachtwoord in", parent=win)
        return
    pico_opnieuw()

def pico_opnieuw():
    global pico_bezig
    pico_bezig = True
    scherm_bezig("Pico sensor", "Pico koppelen", pico_stappen)
    detail_label.configure(text="Dit duurt een paar seconden.")
    threading.Thread(target=pico_werk, args=(wifi_ssid.get(), wifi_wachtwoord.get()), daemon=True).start()

def pico_log(tekst): #de driver praat, wij luisteren
    if "verbonden" in tekst:
        berichten.put(("stap", 0, "ok"))
        berichten.put(("stap", 1, "bezig"))

def pico_werk(ssid, wachtwoord):
    try:
        berichten.put(("stap", 0, "bezig"))
        ip = onboarding.onboard_pico(pico_ble_naam, ssid, wachtwoord, log=pico_log)
        berichten.put(("stap", 1, "ok"))
        berichten.put(("pico_klaar", ip, ""))
    except Exception as e: #zelfde als bij de hub, alles vangen
        berichten.put(("pico_fout", str(e), ""))

#schermen die hub en pico delen
def scherm_bezig(kicker, titel, namen):
    global stap_namen, detail_label, balk, onder_frame
    f = nieuw_scherm()
    kop(f, kicker, titel)
    stap_namen = namen
    for naam in namen:
        label = ttk.Label(f, font=font_stap)
        label.pack(anchor="w", pady=(12, 0))
        stap_labels.append(label)
        stap_status.append("wacht")
    for i in range(len(namen)):
        zet_stap(i, "wacht")
    detail_label = ttk.Label(f, text="", foreground=grijs, wraplength=400, justify="left")
    detail_label.pack(anchor="w", pady=(16, 0))
    balk = ttk.Progressbar(f, mode="indeterminate")
    balk.pack(fill="x", pady=(10, 0))
    balk.start(15)
    onder_frame = ttk.Frame(f) #hier komen de knoppen als het misgaat
    onder_frame.pack(fill="x")

def zet_stap(i, status):
    if i >= len(stap_labels):
        return #scherm is al weg
    stap_status[i] = status
    stap_labels[i].configure(text=tekens[status] + "   " + stap_namen[i], foreground=kleuren[status])

def toon_fout(tekst, opnieuw, terug):
    if balk is None:
        return
    balk.stop()
    balk.pack_forget()
    for i in range(len(stap_status)):
        if stap_status[i] == "bezig":
            zet_stap(i, "fout")
    detail_label.configure(text=tekst, foreground=rood)
    groot_knop(onder_frame, "Opnieuw proberen", opnieuw)
    terug_knop(onder_frame, terug)

def scherm_klaar(titel, tekst):
    f = nieuw_scherm()
    kop(f, "Klaar", titel, tekst)
    beeld = ttk.Label(f)
    beeld.pack(pady=(10, 0))
    gif_afspelen(beeld)
    groot_knop(f, "Klaar", klaar_klik)

def klaar_klik():
    reset_hub()
    scherm_start()

def gif_afspelen(beeld, i=0):
    if not gif_frames:
        try:
            gif = Image.open(deploy_afbeelding)
            for n in range(getattr(gif, "n_frames", 1)):
                gif.seek(n)
                frame_plaatje = gif.convert("RGBA")
                frame_plaatje.thumbnail((170, 170), Image.Resampling.LANCZOS)
                gif_frames.append((ImageTk.PhotoImage(frame_plaatje, master=win), gif.info.get("duration", 60)))
        except OSError:
            return #geen animatie, jammer joh
    if not beeld.winfo_exists():
        return
    plaatje, duur = gif_frames[i]
    beeld.configure(image=plaatje)
    if i < len(gif_frames) - 1:
        win.after(max(20, duur), lambda: gif_afspelen(beeld, i + 1)) #laatste frame blijft staan

#berichten van de threads
def verwerk(soort, a, b):
    global hub_bezig, hub_verzonden, pico_bezig, login_bezig, ingelogd_als
    if soort == "stap":
        zet_stap(a, b)
    elif soort == "tekst":
        if detail_label is not None:
            detail_label.configure(text=a)
    elif soort == "hub_klaar":
        hub_bezig = False
        hub_verzonden = True
        scherm_klaar("Hub gekoppeld", "De DMZ herstart zelf, dat duurt even.")
    elif soort == "hub_fout":
        hub_bezig = False
        toon_fout(a, hub_opnieuw, hub_terug)
    elif soort == "pico_klaar":
        pico_bezig = False
        wifi_wachtwoord.set("") #wachtwoord uit het venster
        scherm_klaar("Pico verbonden", "De Pico zit op je wifi, ip " + a)
    elif soort == "pico_fout":
        pico_bezig = False
        toon_fout(a, pico_opnieuw, scherm_pico)
    elif soort == "login_ok":
        login_bezig = False
        mitm_wachtwoord.set("")
        ingelogd_als = mitm_gebruiker.get().strip()
        scherm_start()
    elif soort == "login_fout":
        login_bezig = False
        mitm_wachtwoord.set("")
        if a == "Credentials invalid.": #gebruikersnaam laten staan, scheelt typen
            a = "Gebruikersnaam of wachtwoord klopt niet."
        elif b == "wis":
            mitm_gebruiker.set("")
        if login_knop is not None and login_knop.winfo_exists():
            login_knop.configure(text="Inloggen", state="normal")
            login_fout.configure(text=a)

def poll():
    global poll_id
    while not berichten.empty():
        verwerk(*berichten.get())
    poll_id = win.after(100, poll)

#resetten en sluiten
def reset_hub():
    global hub, config, provision_klaar, hub_bezig, hub_verzonden
    hub = None
    config = None
    provision_klaar = False
    hub_bezig = False
    hub_verzonden = False

def sluit_reden(): #main.py vraagt dit voordat die zelf dichtgaat
    if hub_bezig or pico_bezig:
        return "wacht tot de onboarding klaar is"
    if hub and not hub_verzonden:
        return "stuur eerst de config naar de DMZ, anders ben je het hubtoken kwijt"
    return ""

def sluiten():
    if hub_bezig or pico_bezig:
        messagebox.showwarning("bezig", "wacht tot de onboarding klaar is", parent=win)
        return
    if hub and not hub_verzonden:
        if not messagebox.askyesno("hubtoken", token_kwijt, parent=win):
            return
    if poll_id is not None:
        win.after_cancel(poll_id)
    win.destroy()

#main
def open_onboarding(parent=None, gebruikersnaam=""):
    global win, frame, ingelogd_als, hub_naam_var, sensor_naam_var, wifi_ssid, wifi_wachtwoord, toon_var, mitm_gebruiker, mitm_wachtwoord, dmz_foto, pico_foto, pico_bezig, login_bezig
    win = tk.Tk() if parent is None else tk.Toplevel(parent)
    win.withdraw()
    frame = None
    thema_laden()
    win.title("AEGIS Onboarding")
    win.resizable(False, False)
    win.minsize(460, 120)
    if os.name == "nt" and os.path.exists(ico_bestand):
        try:
            win.iconbitmap(ico_bestand)
        except tk.TclError:
            pass #icoon kapot, kan me niks schelen

    hub_naam_var = tk.StringVar(value=hub_naam)
    sensor_naam_var = tk.StringVar(value=sensor_naam)
    wifi_ssid = tk.StringVar()
    wifi_wachtwoord = tk.StringVar()
    toon_var = tk.BooleanVar(value=False)
    mitm_gebruiker = tk.StringVar()
    mitm_wachtwoord = tk.StringVar()
    ingelogd_als = gebruikersnaam
    dmz_foto = foto_laden(dmz_afbeelding, (130, 90))
    pico_foto = foto_laden(pico_afbeelding, (130, 90))
    gif_frames.clear()
    reset_hub()
    pico_bezig = False
    login_bezig = False

    if parent is None: #midden van het scherm
        x = (win.winfo_screenwidth() - 460) // 2
        y = (win.winfo_screenheight() - 420) // 2
    else:
        x = parent.winfo_rootx() + 60
        y = parent.winfo_rooty() + 40
    win.geometry("+" + str(max(x, 0)) + "+" + str(max(y, 0))) #alleen positie, de grootte regelt tk zelf
    win.protocol("WM_DELETE_WINDOW", sluiten)
    win.sluit_reden = sluit_reden

    if parent is None:
        scherm_login()
    else:
        scherm_start()
    win.deiconify()
    poll()

    if parent is None:
        win.mainloop()
        return None
    return win

if __name__ == "__main__":
    open_onboarding()
