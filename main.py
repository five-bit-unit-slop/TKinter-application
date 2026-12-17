# ballz
import tkinter as tk
from tkinter import ttk, messagebox
import json, os, sys, threading
from datetime import datetime

from drivers import mitm, namen
import onboardingTK

# Maak het venster en zet het Azure light-thema aan.
root = tk.Tk()
root.title("AEGIS Desktop")

if getattr(sys, "frozen", False): # pyinstaller eenfile, logboek naast de exe zodat het blijft staan
    map_van_app = sys._MEIPASS
    logboek_bestand = os.path.join(os.path.dirname(sys.executable), "logboek.json")
else:
    map_van_app = os.path.dirname(os.path.abspath(__file__))
    logboek_bestand = os.path.join(map_van_app, "logboek.json")
thema_bestand = os.path.join(map_van_app, "azure.tcl")
ico_bestand = os.path.join(map_van_app, "aegis.ico")
root.tk.call("source", thema_bestand)
root.tk.call("set_theme", "light")

# Windows-venstericoon.
if os.name == "nt":
    root.iconbitmap(ico_bestand)

systeem_actief = False
huidige_gebruiker = ""
onboarding_venster = None
sensor_info = {}


def log_gebeurtenis(bericht):

    tijdstip = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

    gebeurtenis = {"tijdstip": tijdstip,
        "bericht": bericht}

    try:
        if os.path.exists(logboek_bestand):
            try:
                with open(logboek_bestand, "r", encoding="utf-8") as file:
                    gebeurtenissen = json.load(file)
                if not isinstance(gebeurtenissen, list):
                    gebeurtenissen = []
            except json.JSONDecodeError:
                gebeurtenissen = []
        else:
            gebeurtenissen = []

        gebeurtenissen.append(gebeurtenis)
        with open(logboek_bestand, "w", encoding="utf-8") as file:
            json.dump(gebeurtenissen, file, indent=4, ensure_ascii=False)

    except (OSError, json.JSONDecodeError, ValueError) as e:
        messagebox.showerror("Logboekfout",f"Gebeurtenis kon niet worden opgeslagen:\n{e}")

def verwijder_logboek(logtekst):

    bevestiging = messagebox.askyesno("Geschiedenis verwijderen",
        "Weet je zeker dat je de volledige logboekgeschiedenis wilt verwijderen?")

    if bevestiging:

        try:
            # Leeg logboekbestand opslaan
            with open(logboek_bestand, "w", encoding="utf-8") as file:
                json.dump([], file)

            # Tekstvenster leegmaken
            logtekst.config(state="normal")
            logtekst.delete("1.0", tk.END)
            logtekst.insert(tk.END, "Er zijn nog geen gebeurtenissen.")
            logtekst.config(state="disabled")

            messagebox.showinfo(
                "Logboek",
                "De volledige logboekgeschiedenis is verwijderd.")

        except OSError as e:
            messagebox.showerror("Fout",f"Het logboek kon niet worden verwijderd:\n{e}")

def toon_logboek():
    logtab = tk.Toplevel(root)
    logtab.title("Gebeurtenissenlogboek")
    logtab.geometry("550x400")

    ttk.Label(logtab,text="Gebeurtenissenlogboek",font=("Arial", 18, "bold")).pack(pady=15)

    logtekst = tk.Text(logtab,width=60,height=17,font=("Arial", 10),state="disabled")
    logtekst.pack(padx=15, pady=10, fill="both", expand=True)
    verwijderbutton = ttk.Button(logtab,
        text="Geschiedenis verwijderen",
        command=lambda: verwijder_logboek(logtekst))

    verwijderbutton.pack(pady=10)

    try:
        if os.path.exists(logboek_bestand):
            with open(logboek_bestand, "r", encoding="utf-8") as file:
                gebeurtenissen = json.load(file)
            if not isinstance(gebeurtenissen, list):
                raise ValueError("Ongeldig logboekformaat.")
        else:
            gebeurtenissen = []

        logtekst.config(state="normal")

        if gebeurtenissen:
            for gebeurtenis in reversed(gebeurtenissen):
                logtekst.insert(tk.END,f'{gebeurtenis["tijdstip"]} - 'f'{gebeurtenis["bericht"]}\n')
        else:
            logtekst.insert(tk.END,"Er zijn nog geen gebeurtenissen.")

        logtekst.config(state="disabled")

    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as e:

        logtab.destroy()
        messagebox.showerror("Logboekfout",f"Het logboek kon niet worden geladen:\n{e}")

def inloggen():
    global huidige_gebruiker

    input_username = userentry.get().strip()
    input_pass = passentry.get()

    if not input_username or not input_pass:
        foutmelding.config(text="Vul een gebruikersnaam en wachtwoord in.")
        return

    huidige_gebruiker = input_username

    foutmelding.config(text="Bezig met inloggen...")
    loginbutton.config(state="disabled")

    def login_uitvoeren():
        try:
            mitm.login(input_username, input_pass)
        except ValueError as e:
            bericht = str(e)
            root.after(0, lambda bericht=bericht: login_mislukt(bericht, wis_gebruiker=True))
        except OSError as e:
            bericht = str(e)
            root.after(0, lambda bericht=bericht: login_mislukt(bericht, wis_gebruiker=False))
        else:
            root.after(0, login_gelukt)

    threading.Thread(target=login_uitvoeren, daemon=True).start() # anders bevriest het venster tijdens de request

def vergroot_voor_dashboard():
    # Het dashboard heeft meer ruimte nodig dan het inlogscherm,
    # anders vallen de knoppen onderaan buiten beeld.
    root.update_idletasks()

    scherm_breedte = root.winfo_screenwidth()
    scherm_hoogte = root.winfo_screenheight()

    breedte = max(1000, dashboard_frame.winfo_reqwidth() + 100)
    hoogte = max(760, dashboard_frame.winfo_reqheight() + 100)

    # Nooit groter dan het scherm.
    breedte = min(breedte, scherm_breedte - 80)
    hoogte = min(hoogte, scherm_hoogte - 80)

    x = max((scherm_breedte - breedte) // 2, 0)
    y = max((scherm_hoogte - hoogte) // 2, 0)

    root.geometry(f"{breedte}x{hoogte}+{x}+{y}")
    root.minsize(breedte, hoogte)

def login_gelukt():
    loginbutton.config(state="normal")
    foutmelding.config(text="")
    log_gebeurtenis("Gebruiker ingelogd")
    login_frame.pack_forget()
    dashboard_frame.pack(fill="both", expand=True, padx=25, pady=25)
    vergroot_voor_dashboard()

def login_mislukt(bericht, wis_gebruiker):
    loginbutton.config(state="normal")
    if bericht == "Credentials invalid.":
        bericht = "Gebruikersnaam of wachtwoord is onjuist."
    foutmelding.config(text=bericht)
    passentry.delete(0, tk.END)
    if wis_gebruiker:
        userentry.delete(0, tk.END)
        userentry.focus_set()
    else:
        passentry.focus_set()

formaat_activatiecode = "XXXX-XXXX-XXXX" # staat alvast in het veld, hoef je niet zelf te raden
reg_code_placeholder = False

def code_placeholder_aan(event=None):
    global reg_code_placeholder

    if reg_code.get().strip():
        return

    reg_code_placeholder = True
    reg_code.configure(foreground="gray")
    reg_code.delete(0, tk.END)
    reg_code.insert(0, formaat_activatiecode)

def code_placeholder_weg(event=None):
    global reg_code_placeholder

    if not reg_code_placeholder:
        return

    reg_code_placeholder = False
    reg_code.delete(0, tk.END)
    reg_code.configure(foreground="black")

def toon_registratie():
    global reg_code_placeholder

    foutmelding.config(text="")
    reg_fout.config(text="")
    reg_wachtwoord.delete(0, tk.END)
    reg_code_placeholder = False
    reg_code.delete(0, tk.END)
    code_placeholder_aan()
    login_frame.pack_forget()
    registratie_frame.pack(expand=True)
    reg_gebruiker.focus_set()

def toon_login():
    registratie_frame.pack_forget()
    login_frame.pack(expand=True)
    userentry.focus_set()

def reg_mislukt(bericht):
    reg_knop.config(state="normal")
    terug_knop.config(state="normal")

    vertaling = {
        "Username already exists.": "Deze gebruikersnaam bestaat al.",
        "Invalid or already used activation code.": "Ongeldige of al gebruikte activatiecode.",
        "Register is disabled at this moment.": "Registreren is momenteel uitgeschakeld.",
    }
    reg_fout.config(text=vertaling.get(bericht, bericht))

def reg_gelukt(gebruikersnaam):
    reg_knop.config(state="normal")
    terug_knop.config(state="normal")

    toon_login()
    userentry.delete(0, tk.END)
    userentry.insert(0, gebruikersnaam)
    passentry.delete(0, tk.END)
    passentry.focus_set()
    foutmelding.config(text="Account aangemaakt, log nu in.")
    messagebox.showinfo("Account aangemaakt", "Je account is aangemaakt. Log in met je nieuwe gegevens.", parent=root)

def registreren():
    gebruikersnaam = reg_gebruiker.get().strip()
    wachtwoord = reg_wachtwoord.get()
    code = "" if reg_code_placeholder else reg_code.get().strip() # placeholder telt niet als code

    if not gebruikersnaam or not wachtwoord or not code:
        reg_fout.config(text="Vul alle velden in.")
        return

    reg_knop.config(state="disabled")
    terug_knop.config(state="disabled")
    reg_fout.config(text="Bezig met registreren...")

    def register_uitvoeren():
        try:
            mitm.register(gebruikersnaam, wachtwoord, code)
        except (OSError, ValueError) as e:
            bericht = str(e)
            root.after(0, lambda bericht=bericht: reg_mislukt(bericht))
        else:
            root.after(0, lambda: reg_gelukt(gebruikersnaam))

    threading.Thread(target=register_uitvoeren, daemon=True).start()

def toon_onboarding():
    global onboarding_venster

    if onboarding_venster is not None and onboarding_venster.winfo_exists():
        onboarding_venster.lift()
        onboarding_venster.focus_set()
        return

    onboarding_venster = onboardingTK.open_onboarding(root, huidige_gebruiker) # zelfde proces, dus mitm.user_token blijft geldig

def sluit_desktop():
    venster = onboarding_venster

    if venster is not None and venster.winfo_exists():
        try:
            reden = venster.sluit_reden()
        except (AttributeError, tk.TclError):
            reden = ""

        if reden:
            venster.lift()
            venster.focus_set()
            messagebox.showwarning("onboarding", reden, parent=root)
            return

    root.destroy()

def systeem_wijzigen():
    global systeem_actief

    if systeem_actief:
        systeem_actief = False
        activelabel.config(text="Systeem inactief", foreground="red")
        activatebutton.config(text="Activeer systeem")
        log_gebeurtenis("Systeem gedeactiveerd")

    else:
        systeem_actief = True
        activelabel.config(text="Systeem actief", foreground="green")
        activatebutton.config(text="Deactiveer systeem")
        log_gebeurtenis("Systeem geactiveerd")

def lijst_van(gegevens):
    if isinstance(gegevens, list):
        return gegevens
    if isinstance(gegevens, dict):
        return list(gegevens.values())
    return []

def toon_sensoren(data):
    sensorenlijst.delete(*sensorenlijst.get_children())
    sensor_info.clear() #anders staan er oude items in na vernieuwen
    totaal = 0
    actief = 0
    for gateway in data["gateways"]:
        gateway_id = gateway.get("gateway_id", "")
        gateway_naam = namen.hub_naam(gateway_id) or gateway_id or "Onbekende hub"
        hub_item = sensorenlijst.insert(
            "","end",text=gateway_naam,values=("", "Hub"))
        sensor_info[hub_item] = {
            "type": "hub",
            "naam": gateway_naam,
            "gateway_id": gateway_id,
        }
        apparaten = lijst_van(gateway.get("devices", []))
        for apparaat in apparaten:
            apparaat_naam = apparaat.get("name") or apparaat.get("id", "Onbekend apparaat")
            apparaat_item = sensorenlijst.insert(
                hub_item,
                "end",
                text=apparaat_naam,
                values=("", "Apparaat"))
            sensor_info[apparaat_item] = {
                "type": "device",
                "naam": apparaat_naam,
                "gateway_id": gateway_id,
                "device_uuid": apparaat.get("id", ""),
            }
            sensoren = lijst_van(apparaat.get("sensors", []))
            for sensor in sensoren:
                totaal += 1
                sensor_naam = (
                    sensor.get("name")
                    or sensor.get("sensor")
                    or sensor.get("type")
                    or "Onbekende sensor")
                if sensor.get("is_active") is True:
                    status = "Actief"
                    actief += 1
                elif sensor.get("is_active") is False:
                    status = "Inactief"
                else:
                    status = "Onbekend"
                sensor_item = sensorenlijst.insert(apparaat_item,"end",text=sensor_naam,values=(apparaat_naam, status))
                sensor_info[sensor_item] = {
                    "type": "sensor",
                    "naam": sensor_naam,
                    "gateway_id": gateway_id,
                    "device_id": apparaat_naam, #naam zoals "pico-001", niet de uuid
                    "device_uuid": apparaat.get("id", ""),
                    "sensor_uuid": sensor.get("id", ""),
                    "sensor_naam": sensor_naam,
                    "sensor_type": sensor.get("sensor_type", ""),
                    "sensor_unit": sensor.get("unit", ""),
                }
    totaallabel.config(text=f"Totaal sensoren: {totaal}")
    actieflabel.config(text=f"Actieve sensoren: {actief}")

def haal_sensoren_op():
    vernieuwbutton.config(state="disabled")
    sensor_fout.config(text="Sensoren ophalen...")
    def ophalen():
        try:
            data = mitm.get_inventory()
        except (OSError, ValueError) as e:
            bericht = str(e)
            root.after(0, lambda bericht=bericht: sensoren_mislukt(bericht))
        else:
            root.after(0, lambda data=data: sensoren_gelukt(data))
    threading.Thread(target=ophalen, daemon=True).start()

def sensoren_gelukt(data):
    vernieuwbutton.config(state="normal")
    sensor_fout.config(text="")
    try:
        toon_sensoren(data)
    except (AttributeError, TypeError, KeyError) as e:
        sensor_fout.config(text=f"Ongeldige sensorgegevens: {e}")

def sensoren_mislukt(bericht):
    vernieuwbutton.config(state="normal")
    sensor_fout.config(text=bericht)

# Sensordata
def tijd_leesbaar(tijdstekst): # iso utc uit de db naar lokale tijd, kut Z eraf slopen
    if not tijdstekst:
        return "-"
    try:
        tijd = datetime.fromisoformat(str(tijdstekst).replace("Z", "+00:00"))
        return tijd.astimezone().strftime("%d-%m-%Y %H:%M:%S")
    except ValueError:
        return str(tijdstekst)

def getal_van(waarde): # "0.000" is een string, geen getal, want json
    try:
        return float(waarde)
    except (TypeError, ValueError):
        return None

def meting_uitleg(meting): # ruwe db-meuk naar iets wat je aan een mens durft te laten zien
    waarde = meting.get("value", "")
    eenheid = meting.get("unit", "") or ""
    soort = (meting.get("sensor_type") or "").lower()
    naam = (meting.get("sensor") or "").lower()
    getal = getal_van(waarde)
    aan = getal is not None and getal >= 0.5

    if soort == "button" or naam == "button":
        return "Ingedrukt" if aan else "Losgelaten"
    if soort == "motion" or naam == "pir":
        return "Beweging gedetecteerd" if aan else "Geen beweging"
    if soort == "light" or naam == "ldr":
        return "Lichtwaarde"
    if eenheid == "bool":
        return "Aan" if aan else "Uit"
    return f"{waarde} {eenheid}".strip() or "-"

def ruwe_waarde(meting): # gewoon wat er echt in de db staat, voor als iemand het niet vertrouwt
    return f"{meting.get('value', '')} {meting.get('unit', '')}".strip() or "-"

def toon_sensor_data():
    geselecteerd = sensorenlijst.selection()
    if not geselecteerd:
        messagebox.showwarning("Geen sensor geselecteerd",
            "Selecteer eerst een sensor.")
        return

    gegevens = sensor_info.get(geselecteerd[0])
    if not gegevens or gegevens.get("type") != "sensor":
        messagebox.showerror("Fout", "Sensorgegevens niet gevonden.")
        return

    gateway_id = gegevens["gateway_id"]
    device_id = gegevens["device_id"]
    sensor_naam = gegevens["sensor_naam"]
    datavenster = tk.Toplevel(root)
    datavenster.title("Sensordata")
    datavenster.geometry("640x460")
    datavenster.minsize(560, 360)
    ttk.Label(datavenster, text=f"Metingen van {sensor_naam}",
        font=("Arial", 16, "bold")).pack(pady=(15, 5))
    statuslabel = ttk.Label(datavenster, text="Metingen ophalen...")
    statuslabel.pack(pady=(0, 8))

    tabel = ttk.Frame(datavenster)
    tabel.pack(padx=15, pady=5, fill="both", expand=True)

    metingenlijst = ttk.Treeview(tabel, columns=("tijd", "meting", "ruw"), show="headings", height=12)
    metingenlijst.heading("tijd", text="Tijdstip")
    metingenlijst.heading("meting", text="Meting")
    metingenlijst.heading("ruw", text="Ruwe waarde")
    metingenlijst.column("tijd", width=170, anchor="w")
    metingenlijst.column("meting", width=190, anchor="w")
    metingenlijst.column("ruw", width=110, anchor="w")
    metingenlijst.pack(side="left", fill="both", expand=True)

    data_scroll = ttk.Scrollbar(tabel, orient="vertical", command=metingenlijst.yview)
    data_scroll.pack(side="right", fill="y")
    metingenlijst.configure(yscrollcommand=data_scroll.set)

    verversknop = ttk.Button(datavenster, text="Vernieuwen")
    verversknop.pack(pady=(5, 12))

    def data_ophalen():
        statuslabel.config(text="Metingen ophalen...")
        verversknop.config(state="disabled")

        def ophalen():
            try:
                resultaat = mitm.get_data(gateway_id, device_id, limit=100)
                metingen = resultaat["measurements"]
            except (OSError, ValueError, KeyError) as e:
                bericht = str(e)
                root.after(0, lambda bericht=bericht: data_mislukt(
                    datavenster, statuslabel, verversknop, bericht))
            else:
                root.after(0, lambda: data_laten_zien(datavenster,
                    metingenlijst, statuslabel, verversknop, metingen, sensor_naam))

        threading.Thread(target=ophalen, daemon=True).start()

    verversknop.config(command=data_ophalen)
    data_ophalen()

def data_laten_zien(venster, metingenlijst, statuslabel, verversknop, metingen, sensor_naam):
    if not venster.winfo_exists(): # venster al dichtgeklikt voordat de server klaar was, boeie
        return
    verversknop.config(state="normal")
    metingenlijst.delete(*metingenlijst.get_children())
    aantal = 0
    for meting in metingen:
        if meting.get("sensor") == sensor_naam or not meting.get("sensor"):
            metingenlijst.insert("", "end", values=(
                tijd_leesbaar(meting.get("measured_at")),
                meting_uitleg(meting),
                ruwe_waarde(meting)))
            aantal += 1
    if aantal == 0:
        statuslabel.config(text="Er zijn geen metingen gevonden voor deze sensor.")
    elif aantal == 1:
        statuslabel.config(text="1 meting gevonden (nieuwste eerst)")
    else:
        statuslabel.config(text=f"{aantal} metingen gevonden (nieuwste eerst)")

def data_mislukt(venster, statuslabel, verversknop, bericht):
    if not venster.winfo_exists():
        return
    verversknop.config(state="normal")
    statuslabel.config(text="Ophalen van metingen mislukt.")
    messagebox.showerror("Fout bij ophalen", bericht, parent=venster)

def schakel_sensor_uit_knop():
    selectie = sensorenlijst.selection()
    if not selectie:
        messagebox.showwarning("Geen sensor", "Selecteer eerst een sensor.")
        return
    gegevens = sensor_info.get(selectie[0])
    if not gegevens or gegevens.get("type") != "sensor":
        messagebox.showerror("Fout", "Sensorinformatie niet gevonden.")
        return
    if not messagebox.askyesno("Sensor uitschakelen","Weet je zeker dat je deze sensor wilt uitschakelen?" ):
        return
    try:
        mitm.update_device(
            mitm.user_token, gegevens["device_id"], {"1": {"sensor": gegevens["sensor_naam"],
                    "type": gegevens["sensor_type"],
                    "unit": gegevens["sensor_unit"],"is_active": False}},
            gateway_id=gegevens["gateway_id"])
        messagebox.showinfo("Gelukt", "Sensor is uitgeschakeld.")
        log_gebeurtenis(f"Sensor uitgeschakeld: {gegevens['sensor_naam']}")
        haal_sensoren_op()
    except Exception as fout:
        messagebox.showerror("Fout", str(fout))


def verwijder_knop():
    selectie = sensorenlijst.selection()
    if not selectie:
        messagebox.showwarning("Geen selectie", "Selecteer eerst een hub, apparaat of sensor.")
        return
    gegevens = sensor_info.get(selectie[0])
    if not gegevens:
        messagebox.showerror("Fout", "Gegevens niet gevonden.")
        return

    if gegevens["type"] == "hub":
        vraag = (f"Weet je zeker dat je hub '{gegevens['naam']}' wilt verwijderen?\n"
            "Alle apparaten, sensoren en metingen eronder gaan ook weg.")
    else:
        vraag = (f"Weet je zeker dat je {gegevens['type']} '{gegevens['naam']}' wilt verwijderen?\n"
            "Dit kan niet ongedaan worden gemaakt.")

    if not messagebox.askyesno("Verwijderen", vraag, icon="warning"):
        return

    knop_verwijderen.config(state="disabled")
    sensor_fout.config(text="Bezig met verwijderen...")

    def verwijderen():
        try:
            if gegevens["type"] == "hub":
                mitm.delete_item(mitm.user_token, gegevens["gateway_id"])
            elif gegevens["type"] == "device":
                mitm.delete_item(mitm.user_token, gegevens["gateway_id"],
                    device_id=gegevens["device_uuid"])
            else:
                mitm.delete_item(mitm.user_token, gegevens["gateway_id"],
                    device_id=gegevens["device_uuid"], sensor_id=gegevens["sensor_uuid"])
        except (OSError, ValueError) as e:
            bericht = str(e)
            root.after(0, lambda bericht=bericht: verwijder_mislukt(bericht))
        else:
            root.after(0, lambda: verwijder_gelukt(gegevens))

    threading.Thread(target=verwijderen, daemon=True).start()


def verwijder_mislukt(bericht):
    knop_verwijderen.config(state="normal")
    sensor_fout.config(text="")
    messagebox.showerror("Fout", bericht)


def verwijder_gelukt(gegevens):
    knop_verwijderen.config(state="normal")
    sensor_fout.config(text="")
    messagebox.showinfo("Gelukt", f"{gegevens['naam']} is verwijderd.")
    log_gebeurtenis(f"{gegevens['type']} verwijderd: {gegevens['naam']}")
    if gegevens["type"] == "hub":
        namen.verwijder_hub(gegevens["gateway_id"])
    haal_sensoren_op()


# Inlogscherm
login_frame = ttk.Frame(root, padding=25)
login_frame.pack(expand=True)

titel = ttk.Label(login_frame, text="AEGIS DESKTOP", font=("Arial", 23, "bold"))
titel.pack(pady=(0, 20))

username = ttk.Label(login_frame, text="Vul je gebruikersnaam in")
username.pack(anchor="w")
userentry = ttk.Entry(login_frame, width=30)
userentry.pack(pady=(5, 15))

password = ttk.Label(login_frame, text="Vul je wachtwoord in")
password.pack(anchor="w")
passentry = ttk.Entry(login_frame, width=30, show="*")
passentry.pack(pady=(5, 10))

foutmelding = ttk.Label(login_frame, text="")
foutmelding.pack()

loginbutton = ttk.Button(login_frame, text="Log in", command=inloggen, style="Accent.TButton")
loginbutton.pack(fill="x", pady=10)

registerbutton = ttk.Button(login_frame, text="Registreren", command=toon_registratie)
registerbutton.pack(fill="x")

userentry.focus_set()

# Registratiescherm, gewoon in hetzelfde venster (geen los popup gedoe)
registratie_frame = ttk.Frame(root, padding=25)

ttk.Label(registratie_frame, text="Account aanmaken", font=("Arial", 23, "bold")).pack(pady=(0, 8))
ttk.Label(registratie_frame, text="Je hebt een activatiecode nodig.").pack(pady=(0, 18))

ttk.Label(registratie_frame, text="Gebruikersnaam").pack(anchor="w")
reg_gebruiker = ttk.Entry(registratie_frame, width=30)
reg_gebruiker.pack(pady=(5, 15))

ttk.Label(registratie_frame, text="Wachtwoord").pack(anchor="w")
reg_wachtwoord = ttk.Entry(registratie_frame, width=30, show="*")
reg_wachtwoord.pack(pady=(5, 15))

ttk.Label(registratie_frame, text="Activatiecode").pack(anchor="w")
reg_code = ttk.Entry(registratie_frame, width=30)
reg_code.pack(pady=(5, 10))
reg_code.bind("<FocusIn>", code_placeholder_weg)
reg_code.bind("<FocusOut>", code_placeholder_aan)
code_placeholder_aan()

reg_fout = ttk.Label(registratie_frame, text="", wraplength=300)
reg_fout.pack()

reg_knop = ttk.Button(registratie_frame, text="Registreren", command=registreren, style="Accent.TButton")
reg_knop.pack(fill="x", pady=(10, 5))

terug_knop = ttk.Button(registratie_frame, text="Terug naar inloggen", command=toon_login)
terug_knop.pack(fill="x")

# Het inlogscherm heeft lang niet zoveel ruimte nodig als het dashboard.
root.update_idletasks()

login_breedte = max(login_frame.winfo_reqwidth(), registratie_frame.winfo_reqwidth()) + 40
login_hoogte = max(login_frame.winfo_reqheight(), registratie_frame.winfo_reqheight()) + 40

login_x = max((root.winfo_screenwidth() - login_breedte) // 2, 0)
login_y = max((root.winfo_screenheight() - login_hoogte) // 2, 0)

root.geometry(f"{login_breedte}x{login_hoogte}+{login_x}+{login_y}")

# Dashboard: dit frame wordt pas zichtbaar na het inloggen.
dashboard_frame = ttk.Frame(root)

ttk.Label(dashboard_frame, text="AEGIS Desktop", font=("Arial", 20, "bold")).pack(pady=(0, 8))
ttk.Label(dashboard_frame, text="Je bent ingelogd").pack()

# Datum en tijd
def update_datetime():
    now = datetime.now()

    datum = now.strftime("%d-%m-%Y")
    tijd = now.strftime("%H:%M:%S")

    datelabel.config(text=f"{datum}")
    timelabel.config(text=f"{tijd}")

    root.after(1000, update_datetime)
datelabel = ttk.Label(dashboard_frame, text="", font=("Arial", 11))
datelabel.pack()

timelabel = ttk.Label(dashboard_frame, text="", font=("Arial", 11))
timelabel.pack(pady=3)

update_datetime()

activelabel = ttk.Label(dashboard_frame, text="Systeem inactief", font=("Arial", 14))
activelabel.pack(pady=8)
activatebutton = ttk.Button(dashboard_frame, text="Activeer systeem", command=systeem_wijzigen, style="Accent.TButton")
activatebutton.pack(pady=(0, 10))

knoppen = ttk.Frame(dashboard_frame)
knoppen.pack(pady=10)

onboardingbutton = ttk.Button(knoppen, text="Onboarding", command=toon_onboarding, style="Accent.TButton")
onboardingbutton.pack(side="left", padx=(0, 8))

logboekbutton = ttk.Button(knoppen, text="Bekijk gebeurtenissenlogboek", command=toon_logboek)
logboekbutton.pack(side="left")

# Sensoroverzicht
sensorframe = ttk.LabelFrame(dashboard_frame, text="Sensoroverzicht", padding=10)
sensorframe.pack(fill="both", expand=True, pady=8)

totaallabel = ttk.Label(sensorframe, text="Totaal sensoren: 0")
totaallabel.pack(anchor="w")

actieflabel = ttk.Label(sensorframe, text="Actieve sensoren: 0")
actieflabel.pack(anchor="w", pady=(0, 8))

sensorlijst = ttk.Frame(sensorframe)
sensorlijst.pack(fill="both", expand=True)

sensorenlijst = ttk.Treeview(sensorlijst,columns=("apparaat", "status"),show="tree headings",height=5)
sensorenlijst.heading("#0", text="Sensor")
sensorenlijst.heading("apparaat", text="Apparaat")
sensorenlijst.heading("status", text="Status")

sensorenlijst.column("#0", width=150)
sensorenlijst.column("apparaat", width=130)
sensorenlijst.column("status", width=100)

sensorenlijst.pack(side="left", fill="both", expand=True)

sensor_scroll = ttk.Scrollbar(sensorlijst,orient="vertical",command=sensorenlijst.yview)
sensor_scroll.pack(side="right", fill="y")

sensorenlijst.configure(yscrollcommand=sensor_scroll.set)

sensor_fout = ttk.Label(sensorframe, text="", foreground="red")
sensor_fout.pack(anchor="w", pady=5)

sensor_knoppen = ttk.Frame(sensorframe)
sensor_knoppen.pack(fill="x", pady=5)

ttk.Button(sensor_knoppen,text="Sensordata bekijken",command=toon_sensor_data).pack(side="left", padx=5)

knop_sensor_uit = ttk.Button(sensor_knoppen,text="Sensor uitschakelen", command=schakel_sensor_uit_knop)
knop_sensor_uit.pack(side="left", padx=5)

knop_verwijderen = ttk.Button(sensor_knoppen,text="Sensor verwijderen", command=verwijder_knop)
knop_verwijderen.pack(side="left", padx=5)

vernieuwbutton = ttk.Button(sensor_knoppen,text="Sensoren vernieuwen",command=haal_sensoren_op)
vernieuwbutton.pack(side="left", padx=5)


root.protocol("WM_DELETE_WINDOW", sluit_desktop)
root.mainloop()
