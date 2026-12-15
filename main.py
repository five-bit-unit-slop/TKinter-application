# ballz
import tkinter as tk
from tkinter import ttk, messagebox
import json, os, threading
from datetime import datetime

from drivers import mitm
import onboardingTK

# Maak het venster en zet het Azure light-thema aan.
root = tk.Tk()
root.title("AEGIS Desktop")
root.geometry("800x600")

map_van_app = os.path.dirname(os.path.abspath(__file__))
thema_bestand = os.path.join(map_van_app, "azure.tcl")
logboek_bestand = os.path.join(map_van_app, "logboek.json")
ico_bestand = os.path.join(map_van_app, "aegis.ico")
root.tk.call("source", thema_bestand)
root.tk.call("set_theme", "light")

# Windows-venstericoon.
if os.name == "nt":
    root.iconbitmap(ico_bestand)

systeem_actief = False
huidige_gebruiker = ""
onboarding_venster = None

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

def login_gelukt():
    loginbutton.config(state="normal")
    foutmelding.config(text="")
    log_gebeurtenis("Gebruiker ingelogd")
    login_frame.pack_forget()
    dashboard_frame.pack(fill="both", expand=True, padx=25, pady=25)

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
    totaal = 0
    actief = 0
    for gateway in data["gateways"]:
        gateway_naam = gateway.get("gateway_id", "Onbekende hub")
        hub_item = sensorenlijst.insert(
            "","end",text=gateway_naam,values=("", "Hub"))
        apparaten = lijst_van(gateway.get("devices", []))
        for apparaat in apparaten:
            apparaat_naam = apparaat.get("name") or apparaat.get("id", "Onbekend apparaat")
            apparaat_item = sensorenlijst.insert(
                hub_item,
                "end",
                text=apparaat_naam,
                values=("", "Apparaat"))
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
                sensorenlijst.insert(apparaat_item,"end",text=sensor_naam,values=(apparaat_naam, status))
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

def open_deur():
    if systeem_actief:
        deurstatus.config(text="Status: open", foreground="red")
        log_gebeurtenis("Deur geopend")

def open_achterdeur():
    if systeem_actief:
        achterdeurstatus.config(text="Status: open", foreground="red")
        log_gebeurtenis("Achterdeur geopend")

def open_achterraam():
    if systeem_actief:
        achterraamstatus.config(text="Status: open", foreground="red")
        log_gebeurtenis("Achterraam geopend")

def open_garagedeur():
    if systeem_actief:
        garagedeurstatus.config(text="Status: open", foreground="red")
        log_gebeurtenis("Garagedeur geopend")

def onclick_alarm_activate():
    if systeem_actief:
        alarm.config(text="Alarm: aan")
        log_gebeurtenis("Alarm geactiveerd")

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

# Dashboard: dit frame wordt pas zichtbaar na het inloggen.
dashboard_frame = ttk.Frame(root)

ttk.Label(dashboard_frame, text="AEGIS Desktop", font=("Arial", 20, "bold")).pack(pady=(0, 10))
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
activelabel.pack(pady=10)
activatebutton = ttk.Button(dashboard_frame, text="Activeer systeem", command=systeem_wijzigen, style="Accent.TButton")
activatebutton.pack(pady=(0, 20))

# Deur
deurframe = ttk.Frame(dashboard_frame)
deurframe.pack(fill="x", pady=5)
ttk.Label(deurframe, text="Deur", width=15).pack(side="left")
deurstatus = ttk.Label(deurframe, text="Status: dicht", width=15, foreground="green")
deurstatus.pack(side="left")
ttk.Button(deurframe, text="Simuleer opening", command=open_deur).pack(side="right")

# Achterdeur
achterdeurframe = ttk.Frame(dashboard_frame)
achterdeurframe.pack(fill="x", pady=5)
ttk.Label(achterdeurframe, text="Achterdeur", width=15).pack(side="left")
achterdeurstatus = ttk.Label(achterdeurframe, text="Status: dicht", width=15, foreground="green")
achterdeurstatus.pack(side="left")
ttk.Button(achterdeurframe, text="Simuleer opening", command=open_achterdeur).pack(side="right")

# Achterraam
achterraamframe = ttk.Frame(dashboard_frame)
achterraamframe.pack(fill="x", pady=5)
ttk.Label(achterraamframe, text="Achterraam", width=15).pack(side="left")
achterraamstatus = ttk.Label(achterraamframe, text="Status: dicht", width=15, foreground="green")
achterraamstatus.pack(side="left")
ttk.Button(achterraamframe, text="Simuleer opening", command=open_achterraam).pack(side="right")

# Garagedeur
garagedeurframe = ttk.Frame(dashboard_frame)
garagedeurframe.pack(fill="x", pady=5)
ttk.Label(garagedeurframe, text="Garagedeur", width=15).pack(side="left")
garagedeurstatus = ttk.Label(garagedeurframe, text="Status: dicht", width=15, foreground="green")
garagedeurstatus.pack(side="left")
ttk.Button(garagedeurframe, text="Simuleer opening",command=open_garagedeur).pack(side="right")

alarm = ttk.Label(dashboard_frame,text="Alarm: uit")
alarm.pack()
alarmbutton = ttk.Button(dashboard_frame, text="Simuleer activatie",command=onclick_alarm_activate)
alarmbutton.pack()

knoppen = ttk.Frame(dashboard_frame)
knoppen.pack(pady=20)

onboardingbutton = ttk.Button(knoppen, text="Onboarding", command=toon_onboarding, style="Accent.TButton")
onboardingbutton.pack(side="left", padx=(0, 8))

logboekbutton = ttk.Button(knoppen, text="Bekijk gebeurtenissenlogboek", command=toon_logboek)
logboekbutton.pack(side="left")

root.protocol("WM_DELETE_WINDOW", sluit_desktop)
root.mainloop()
