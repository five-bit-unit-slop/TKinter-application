# ballz
import tkinter as tk
from tkinter import ttk, messagebox
import json, hashlib, hmac, os
from datetime import datetime

# Maak het venster en zet het Azure light-thema aan.
root = tk.Tk()
root.title("AEGIS Desktop")
root.geometry("640x480")

map_van_app = os.path.dirname(os.path.abspath(__file__))
thema_bestand = os.path.join(map_van_app, "azure.tcl")
data_bestand = os.path.join(map_van_app, "data.json")
logboek_bestand = os.path.join(map_van_app, "logboek.json")
ico_bestand = os.path.join(map_van_app, "aegis.ico")
root.tk.call("source", thema_bestand)
root.tk.call("set_theme", "light")

# Windows-venstericoon.
if os.name == "nt":
    root.iconbitmap(ico_bestand)

systeem_actief = False
iterations = 600_000

# Autoconfig:
try:
    with open(data_bestand, "r", encoding="utf-8") as file:
        data = json.load(file)

    user_hash = data["Users"][0]["name"]
    pass_hash = data["Users"][0]["pass"]
    salt = bytes.fromhex(data["Validation"][0]["salt"])

    if len(salt) != 16:
        raise ValueError("Salt must be exactly 16 bytes.")

    user_hash = bytes.fromhex(user_hash)
    pass_hash = bytes.fromhex(pass_hash)

    if len(user_hash) != 32 or len(pass_hash) != 32:
        raise ValueError("Stored hashes must be exactly 32 bytes.")

except (OSError, json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as e:
    messagebox.showerror("Configuration error", f"Configuration is invalid or corrupted:\n{e}")
    root.destroy()
    raise SystemExit

def encrypter(text):
    password_hash = hashlib.pbkdf2_hmac("sha256", text.encode("utf-8"), salt, iterations)
    return password_hash

def verifier(text, stored_hash):
    text_hash = encrypter(text)
    return hmac.compare_digest(stored_hash, text_hash)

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
    input_username = userentry.get()
    input_pass = passentry.get()

    username_valid = verifier(input_username, user_hash)
    password_valid = verifier(input_pass, pass_hash)

    if username_valid and password_valid:
        log_gebeurtenis("Gebruiker ingelogd")
        login_frame.pack_forget()
        dashboard_frame.pack(fill="both", expand=True, padx=25, pady=25)
    else:
        foutmelding.config(text="Gebruikersnaam of wachtwoord is onjuist.")
        userentry.delete(0, tk.END)
        passentry.delete(0, tk.END)
        userentry.focus_set()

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
userentry.focus_set()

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

logboekbutton = ttk.Button(dashboard_frame,text="Bekijk gebeurtenissenlogboek",command=toon_logboek)
logboekbutton.pack(pady=20)

root.mainloop()