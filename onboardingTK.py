"""Onboarding voor AEGIS: DMZ hub en Pico sensor.

De schermen komen uit onboarding_wireframes.html en zijn echte Tkinter-schermen
met het Azure-thema. De knoppen en velden zijn gekoppeld aan de echte
onboarding-acties (mitm en drivers.onboarding). Openen vanuit main.py gaat via
open_onboarding(root, gebruikersnaam); los starten kan met python onboardingTK.py.
"""

import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from PIL import Image, ImageTk

from drivers import mitm, onboarding

if getattr(sys, "frozen", False): # pyinstaller eenfile
    MAP_VAN_APP = sys._MEIPASS
else:
    MAP_VAN_APP = os.path.dirname(os.path.abspath(__file__))
THEMA_BESTAND = os.path.join(MAP_VAN_APP, "azure.tcl")
ICO_BESTAND = os.path.join(MAP_VAN_APP, "aegis.ico")
DMZ_AFBEELDING = os.path.join(MAP_VAN_APP, "assets", "onboarding", "DMZ.png")
PICO_AFBEELDING = os.path.join(MAP_VAN_APP, "assets", "onboarding", "PICO.png")
DEPLOY_AFBEELDING = os.path.join(MAP_VAN_APP, "assets", "onboarding", "deploy_ok.gif") # van istmanagement.com, checkmark animatie

token_kwijt = "De hub is aangemaakt, maar de config is nog niet naar de DMZ gestuurd.\nHet hubtoken kan je daarna niet meer terughalen. Toch doorgaan?"

ACCENT = "#007fff"
MUTED = "#667586"
STATUS_ACHTERGROND = "#eaf4ff"
STATUS_TEKST = "#40566d"
ICOON_LIJN = "#93a1af"
ICOON_GROEN = "#2e9e6b"
FOUT_KLEUR = "#b42318"

VENSTER_BREEDTE = 500
MIN_HOOGTE = 480
RAND_X = 28
WRAP_BREEDTE = VENSTER_BREEDTE - 2 * RAND_X

HUB = [
    {"title": "Een duidelijke stap", "tag": "Eenvoudige start", "lead": "Stel je hub in", "copy": "Zet hem aan en verbind met je netwerk.", "type": "start", "status": "Klaar om te zoeken", "cta": "Zoek mijn hub", "note": "Een duidelijke actie."},
    {"title": "Korte controle", "tag": "Vooraf", "lead": "Voor we starten", "copy": "Controleer dit.", "type": "check", "status": "Hub is klaar", "cta": "Verder", "note": "Korte controle."},
    {"title": "Eerst automatisch", "tag": "Geen keuzes nodig", "lead": "We zoeken je hub", "copy": "Eerst zoeken we op het netwerk.", "type": "auto", "status": "Bluetooth als niet gevonden", "cta": "Start", "note": "Bluetooth alleen als het nodig is."},
    {"title": "Drie stappen", "tag": "Voortgang", "lead": "Hub instellen", "copy": "Wij regelen de techniek.", "type": "steps", "status": "Stap 1 van 3", "cta": "Start", "note": "Toont wat volgt."},
    {"title": "Duidelijke naam", "tag": "Naam uitgelegd", "lead": "Geef de sensor een naam", "copy": "Deze naam staat in AEGIS.", "type": "name", "status": "Bijvoorbeeld: Hal sensor", "cta": "Verder", "note": "Legt de naam uit."},
    {"title": "Hub gevonden", "tag": "Controleer hub", "lead": "We vonden je hub", "copy": "Klaar om instellingen te sturen.", "type": "found", "status": "Gevonden op je netwerk", "cta": "Hub instellen", "note": "Duidelijke vondst."},
    {"title": "Geen bestanden", "tag": "Geruststelling", "lead": "Geen bestanden nodig", "copy": "AEGIS stuurt de instellingen.", "type": "explain", "status": "automatisch instellen", "cta": "Stel mijn hub in", "note": "Geen config-jargon."},
    {"title": "Bluetooth als reserve", "tag": "Opnieuw proberen", "lead": "Hub niet gevonden?", "copy": "Eerst zoeken we op je netwerk.", "type": "fallback", "status": "Bluetooth als reserve", "cta": "Zoek netwerk", "note": "Duidelijke reserveoptie."},
    {"title": "Stappen in beeld", "tag": "Status", "lead": "Hub klaarmaken", "copy": "Je ziet elke stap.", "type": "timeline", "status": "DMZ zoeken...", "cta": "Start", "note": "Duidelijke voortgang."},
    {"title": "Kies een plek", "tag": "Plek eerst", "lead": "Waar staat de hub?", "copy": "Kies een herkenbare naam.", "type": "place", "status": "Later aanpasbaar", "cta": "Verder", "note": "Begint met de plek."},
]

PICO = [
    {"title": "Drie korte stappen", "tag": "Begeleid", "lead": "Verbind je Pico", "copy": "Instelstand, wifi, verbinden.", "type": "steps", "status": "Stap 1 van 3", "cta": "Verder", "note": "Een stap tegelijk."},
    {"title": "Klaarzetten", "tag": "Vooraf", "lead": "Maak je Pico klaar", "copy": "Voer eerst deploy_pico.py uit. De Pico verschijnt via Bluetooth.", "type": "check", "status": "Houd hem dichtbij", "cta": "Zoek mijn Pico", "note": "Geen resetknop nodig."},
    {"title": "Vul wifi in", "tag": "Minder fouten", "lead": "Vul je wifi in", "copy": "Gebruik het netwerk van je hub.", "type": "wifi", "status": "Gebruik je thuiswifi", "cta": "Verder", "note": "Alleen naam en wachtwoord."},
    {"title": "Naam uitgelegd", "tag": "Geen jargon", "lead": "We vonden je Pico", "copy": "PICO_setup_ble is de instelnaam.", "type": "found", "status": "Dichtbij en klaar", "cta": "Verbinden", "note": "Bluetoothnaam uitgelegd."},
    {"title": "Wachtwoord help", "tag": "Duidelijke velden", "lead": "Wifi gegevens", "copy": "Zo kan de Pico op je netwerk.", "type": "form", "status": "Wachtwoord verborgen", "cta": "Verbind sensor", "note": "Duidelijk waarom dit nodig is."},
    {"title": "Naam per ruimte", "tag": "Herkenbare naam", "lead": "Waar staat de sensor?", "copy": "Naam in je sensoroverzicht.", "type": "name", "status": "Bijvoorbeeld: Hal sensor", "cta": "Verder", "note": "Herkenbare naam."},
    {"title": "Verbindingsstatus", "tag": "Wat gebeurt er", "lead": "Verbinden met je Pico", "copy": "Houd hem dichtbij en in de instelstand.", "type": "pair", "status": "Zoeken via Bluetooth...", "cta": "Start", "note": "Duidelijke voortgang."},
    {"title": "Kort formulier", "tag": "Een scherm", "lead": "Verbind je sensor", "copy": "Vul naam en wifi in.", "type": "compact", "status": "Pico moet in instelstand staan", "cta": "Verbinden", "note": "Kort voor ervaren gebruikers."},
    {"title": "Opnieuw proberen", "tag": "Opnieuw proberen", "lead": "Pico niet gevonden?", "copy": "Controleer de instelstand.", "type": "trouble", "status": "Wifi gegevens blijven staan", "cta": "Zoek opnieuw", "note": "Duidelijke nieuwe poging."},
    {"title": "Klaar", "tag": "Duidelijk einde", "lead": "Wifi verstuurd", "copy": "De Pico maakt verbinding met je netwerk.", "type": "success", "status": "Wachten op Pico...", "cta": "Afronden", "note": "Toont wat gelukt is."},
]

# Eerste scherm van de echte hub- en Pico-flow (indexen in HUB/PICO).
HUB_EERSTE = 3
PICO_EERSTE = 0


# ---------------------------------------------------------------------------
# Azure-thema en eigen stijlen daarop
# ---------------------------------------------------------------------------
def zorg_voor_thema(root):
    """Laad azure.tcl, zet het lichte thema en maak de eigen stijlen aan."""
    if root.tk.eval("info exists ::aegis_onboarding_thema"):
        return

    root.tk.call("source", THEMA_BESTAND)
    root.tk.call("set_theme", "light")
    # azure.tcl gebruikt 'ttk::style theme use' i.p.v. 'ttk::setTheme';
    # daardoor blijft de Tcl-variabele ttk::currentTheme op 'vista' staan.
    root.tk.call("ttk::setTheme", "azure-light")
    # azure.tcl zet '*font' in de option database. Dat overschrijft de fonts
    # van eigen ttk-styles, dus we wissen de option database.
    root.tk.call("option", "clear")

    def thema_afbeelding(sleutel):
        return root.tk.call("set", f"ttk::theme::azure-light::I({sleutel})")

    def frame_stijl(naam, afbeelding, rand, padding):
        # Hergebruikt de 9-slice-afbeeldingen van het Azure-thema
        # (box-basic, box-accent en card) voor eigen kaderstijlen.
        root.tk.call(
            "ttk::style", "element", "create", f"{naam}.field", "image",
            thema_afbeelding(afbeelding), "-border", rand, "-padding", padding, "-sticky", "news",
        )
        root.tk.call(
            "ttk::style", "layout", f"{naam}.TFrame",
            [f"{naam}.field", "-sticky", "news", "-children", [[f"{naam}.padding", "-expand", "1"]]],
        )

    frame_stijl("Box", "box-basic", 5, 4)
    frame_stijl("BlueBox", "box-accent", 5, 4)
    frame_stijl("Step", "card", 10, 4)

    stijl = ttk.Style(root)
    stijl.configure("Kicker.TLabel", foreground=ACCENT, font=("Segoe UI", 8, "bold"))
    stijl.configure("Lead.TLabel", font=("Segoe UI", 16, "bold"))
    stijl.configure("Copy.TLabel", foreground=MUTED, font=("Segoe UI", 10))
    stijl.configure("Muted.TLabel", foreground=MUTED, font=("Segoe UI", 10))
    stijl.configure("Small.TLabel", foreground=MUTED, font=("Segoe UI", 8))
    stijl.configure("FieldLabel.TLabel", foreground=MUTED, font=("Segoe UI", 8))
    stijl.configure("BoxTitle.TLabel", font=("Segoe UI", 9, "bold"))
    stijl.configure("CardTitle.TLabel", font=("Segoe UI", 11, "bold"))
    stijl.configure("StepTitle.TLabel", font=("Segoe UI", 9, "bold"))
    stijl.configure("ProgressLabel.TLabel", font=("Segoe UI", 9, "bold"))
    stijl.configure("ProgressCount.TLabel", foreground="#718090", font=("Segoe UI", 8))
    stijl.configure("Status.TLabel", background=STATUS_ACHTERGROND, foreground=STATUS_TEKST, padding=(10, 8), font=("Segoe UI", 9))
    stijl.configure("Link.Toolbutton", foreground=MUTED, font=("Segoe UI", 9), padding=(8, 4))
    stijl.configure("Fout.TLabel", foreground=FOUT_KLEUR, font=("Segoe UI", 9))
    # Azure laat de tekst van Accent.TButton zwart; wit op blauw leest beter
    # en past bij het accent uit het thema.
    stijl.configure("Accent.TButton", foreground="#ffffff", font=("Segoe UI", 10, "bold"), padding=(12, 8))
    stijl.map(
        "Accent.TButton",
        foreground=[("disabled", "#e6f2ff"), ("!disabled", "#ffffff")],
    )

    root.tk.setvar("::aegis_onboarding_thema", "1")


# ---------------------------------------------------------------------------
# Hulpjes voor de schermopbouw
# ---------------------------------------------------------------------------
class KeuzeKaart(ttk.Frame):
    """Aanklikbare keuzekaart: blauwe rand als hij gekozen is, grijze anders."""

    def __init__(self, parent, variabele, waarde, titel, sub, on_kies=None):
        super().__init__(parent, style="Box.TFrame", padding=(12, 8), cursor="hand2")
        self.variabele = variabele
        self.waarde = waarde
        self.on_kies = on_kies
        self.titel_label = ttk.Label(self, text=titel, style="BoxTitle.TLabel", cursor="hand2")
        self.titel_label.pack(anchor="w")
        self.sub_label = ttk.Label(self, text=sub, style="Small.TLabel", cursor="hand2")
        self.sub_label.pack(anchor="w")
        for widget in (self, self.titel_label, self.sub_label):
            widget.bind("<Button-1>", self._kies)
        variabele.trace_add("write", self._werk_bij)
        self._werk_bij()

    def _kies(self, _event=None):
        self.variabele.set(self.waarde)

    def _werk_bij(self, *_args):
        gekozen = self.variabele.get() == self.waarde
        self.configure(style="BlueBox.TFrame" if gekozen else "Box.TFrame")
        if self.on_kies and gekozen:
            self.on_kies()


def _teken_icoon(canvas, soort):
    if soort == "hub":
        punten = [9, 3, 35, 3, 41, 3, 41, 9, 41, 27, 41, 33, 35, 33, 9, 33, 3, 33, 3, 27, 3, 9, 3, 3]
        canvas.create_polygon(punten, smooth=True, outline=ICOON_LIJN, fill="white", width=2)
        canvas.create_text(13, 17, text="LED", fill=ICOON_GROEN, font=("Segoe UI", 7), anchor="w")
    else:
        punten = [9, 3, 23, 3, 29, 3, 29, 9, 29, 37, 29, 43, 23, 43, 9, 43, 3, 43, 3, 37, 3, 9, 3, 3]
        canvas.create_polygon(punten, smooth=True, outline=ICOON_LIJN, fill="white", width=2)
        canvas.create_oval(13, 10, 19, 16, fill=ICOON_GROEN, outline="")


def _icoon(parent, soort):
    breedte, hoogte = (44, 36) if soort == "hub" else (32, 46)
    canvas = tk.Canvas(parent, width=breedte, height=hoogte, bg="white", highlightthickness=0)
    _teken_icoon(canvas, soort)
    return canvas


# ---------------------------------------------------------------------------
# De onboarding-app: schermen, echte acties en de Tk-eventloop
# ---------------------------------------------------------------------------
class OnboardingApp:
    def __init__(self, parent=None, gebruikersnaam=""):
        self.parent = parent
        self.eigen_venster = parent is None
        self.win = tk.Tk() if self.eigen_venster else tk.Toplevel(parent)
        self.win.withdraw()
        zorg_voor_thema(self.win)

        self.win.title("AEGIS Onboarding")
        self.win.configure(bg="white")
        self.win.resizable(False, False)
        if os.name == "nt" and os.path.exists(ICO_BESTAND):
            try:
                self.win.iconbitmap(ICO_BESTAND)
            except tk.TclError:
                pass

        self.frame = None
        self.scherm = None
        self._historie = []
        self.cta_knop = None
        self.terug_knop = None
        self.status_var = None
        self._hub08_keuze = None
        self.login_fout_var = None
        self.login_fout_label = None
        self.login_gebruiker_entry = None
        self.login_wachtwoord_entry = None

        # Invoervelden (blijven gevuld tussen de schermen van dezelfde ronde).
        self.mitm_gebruiker = tk.StringVar()
        self.mitm_wachtwoord = tk.StringVar()
        self.ingelogd_als = tk.StringVar(value=gebruikersnaam)
        self.apparaat_naam = tk.StringVar(value="pico-e6647c1567899532") # pico- + chip-id van de huidige pico
        self.pico_naam = tk.StringVar(value="PICO_setup_ble")
        self.wifi_ssid = tk.StringVar()
        self.wifi_wachtwoord = tk.StringVar()

        # Wachtrijen voor achtergrondwerk; de Tk-mainloop pollt ze hieronder.
        self.dmz_berichten = queue.Queue()
        self.pico_berichten = queue.Queue()
        self.login_berichten = queue.Queue()
        self.login_bezig = False

        # Echte onboarding-status.
        self.dmz_bezig = False
        self.pico_bezig = False
        self.dmz_hub = None
        self.dmz_config = None
        self.dmz_verzonden = False
        self.dmz_gevonden = None
        self.dmz_zoekt = False
        self.dmz_gezocht = False
        self.dmz_provision_klaar = False
        self.dmz_provision_fout = None
        self.hub_gestart = False
        self.hub_status = ""
        self.hub_fallback_status = ""
        self.hub_fout = None
        self._hub_toon_fallback = False

        self.pico_gelukt = False
        self.pico_fout = None
        self.pico_ip = ""
        self.pico_status_tekst = ""

        # Ids van de geplande queue-polls, zodat ze bij sluiten netjes stoppen.
        self._na_dmz = None
        self._na_pico = None
        self._na_login = None

        self.dmz_photo = self._laad_afbeelding(DMZ_AFBEELDING)
        self.pico_photo = self._laad_afbeelding(PICO_AFBEELDING)

        self._x, self._y = self._startpositie()
        self.win.protocol("WM_DELETE_WINDOW", self.sluit_app)
        self.win.bind("<Destroy>", self._bij_destroy, add="+")
        self.win.sluit_reden = self.sluit_reden

        if self.eigen_venster:
            self._toon("login")
        else:
            self.ingelogd_als.set(gebruikersnaam)
            self._toon("start")

        self.win.deiconify()
        self._plan("dmz")
        self._plan("pico")
        self._plan("login")

    # -- queue-polls en vensterleven ----------------------------------------
    def _plan(self, soort, vertraging=100):
        methoden = {"dmz": self._verwerk_dmz, "pico": self._verwerk_pico, "login": self._verwerk_login}
        setattr(self, "_na_" + soort, self.win.after(vertraging, methoden[soort]))

    def _stop_polls(self):
        for attr in ("_na_dmz", "_na_pico", "_na_login"):
            na_id = getattr(self, attr, None)
            if na_id is not None:
                try:
                    self.win.after_cancel(na_id)
                except tk.TclError:
                    pass
                setattr(self, attr, None)

    def _bij_destroy(self, event):
        if event.widget is self.win:
            self._stop_polls()

    # -- venster en afbeeldingen --------------------------------------------
    def _startpositie(self):
        self.win.update_idletasks()
        scherm_b = self.win.winfo_screenwidth()
        scherm_h = self.win.winfo_screenheight()
        x = (scherm_b - VENSTER_BREEDTE) // 2
        y = (scherm_h - MIN_HOOGTE) // 2
        if self.parent is not None:
            try:
                px = self.parent.winfo_rootx()
                py = self.parent.winfo_rooty()
                pw = self.parent.winfo_width()
                ph = self.parent.winfo_height()
                if pw > 1 and ph > 1:
                    x = px + (pw - VENSTER_BREEDTE) // 2
                    y = py + (ph - MIN_HOOGTE) // 2
            except tk.TclError:
                pass
        x = max(0, min(x, scherm_b - VENSTER_BREEDTE))
        y = max(0, min(y, scherm_h - MIN_HOOGTE - 40))
        return x, y

    def _laad_afbeelding(self, bestand):
        if not os.path.exists(bestand):
            return None
        try:
            afbeelding = Image.open(bestand).convert("RGBA")
            bbox = afbeelding.getchannel("A").getbbox() # transparante rand eraf snijden
            if bbox:
                afbeelding = afbeelding.crop(bbox)
            afbeelding = afbeelding.convert("RGBa") # premultiplied schalen, anders krijg je een witte rand
            afbeelding.thumbnail((140, 110), Image.Resampling.LANCZOS)
            afbeelding = afbeelding.convert("RGBA")
            canvas = Image.new("RGBA", (160, 126), (255, 255, 255, 0))
            canvas.alpha_composite(afbeelding, ((160 - afbeelding.width) // 2, (126 - afbeelding.height) // 2))
            return ImageTk.PhotoImage(canvas, master=self.win)
        except OSError:
            return None

    def _zet_geometrie(self):
        self.win.update_idletasks()
        hoogte = max(MIN_HOOGTE, self.frame.winfo_reqheight())
        self.win.geometry(f"{VENSTER_BREEDTE}x{hoogte}+{self._x}+{self._y}")

    # -- schermwissel --------------------------------------------------------
    def _toon(self, flow, idx=None, push=False):
        if push and self.scherm is not None and self.scherm[0] in ("hub", "pico"):
            self._historie.append(self.scherm)
        self.scherm = (flow, idx)
        self._bouw_huidig()

    def _bouw_huidig(self):
        if self.frame is not None and self.frame.winfo_exists():
            self.frame.destroy()
        self.cta_knop = None
        self.terug_knop = None
        self.status_var = None
        self._hub08_keuze = None
        self.login_fout_var = None
        self.login_fout_label = None
        self.login_gebruiker_entry = None
        self.login_wachtwoord_entry = None

        flow, idx = self.scherm
        self.frame = ttk.Frame(self.win)
        self.frame.pack(fill="both", expand=True)
        if flow == "login":
            self._bouw_login(self.frame)
        elif flow == "start":
            self._bouw_start(self.frame)
        else:
            self._bouw_wireframe(self.frame, flow == "pico", idx)
        self._zet_geometrie()

    # -- login (alleen als onboarding los wordt gestart) ---------------------
    def _bouw_login(self, parent):
        outer = ttk.Frame(parent, padding=(RAND_X, 24, RAND_X, 16))
        outer.pack(fill="both", expand=True)

        knoppen = ttk.Frame(outer)
        knoppen.pack(side="bottom", fill="x", pady=(14, 0))
        self.cta_knop = ttk.Button(knoppen, text="Inloggen", style="Accent.TButton", command=self._inloggen)
        self.cta_knop.pack(fill="x")

        ttk.Label(outer, text="AEGIS onboarding", style="Kicker.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Log in om te starten", style="Lead.TLabel").pack(anchor="w", pady=(2, 0))
        ttk.Label(
            outer, text="Log in met je MITM-account om hubs te registreren.",
            style="Copy.TLabel", wraplength=WRAP_BREEDTE, justify="left",
        ).pack(anchor="w", pady=(4, 14))

        self.login_gebruiker_entry = self._veld(outer, "Gebruikersnaam", self.mitm_gebruiker)
        self.login_wachtwoord_entry = self._veld(outer, "Wachtwoord", self.mitm_wachtwoord, geheim=True)
        self.login_wachtwoord_entry.bind("<Return>", lambda _e: self._inloggen())

        self.login_fout_var = tk.StringVar(value="")
        self.login_fout_label = ttk.Label(
            outer, textvariable=self.login_fout_var, style="Muted.TLabel",
            wraplength=WRAP_BREEDTE, justify="left",
        )
        self.login_fout_label.pack(anchor="w", pady=(2, 0))

        if self.mitm_gebruiker.get().strip():
            self.login_wachtwoord_entry.focus_set()
        else:
            self.login_gebruiker_entry.focus_set()

    def _login_status(self, tekst, fout=False):
        if self.login_fout_var is None or self.login_fout_label is None:
            return
        if not self.login_fout_label.winfo_exists():
            return
        self.login_fout_var.set(tekst)
        self.login_fout_label.configure(style="Fout.TLabel" if fout else "Muted.TLabel")

    def _inloggen(self):
        if self.login_bezig:
            return
        gebruiker = self.mitm_gebruiker.get().strip()
        wachtwoord = self.mitm_wachtwoord.get()
        if not gebruiker or not wachtwoord:
            self._login_status("Vul een gebruikersnaam en wachtwoord in.", fout=True)
            return
        self.login_bezig = True
        if self.cta_knop is not None:
            self.cta_knop.configure(text="Bezig...", state="disabled")
        self._login_status("Bezig met inloggen...")

        def login_uitvoeren():
            try:
                mitm.login(gebruiker, wachtwoord)
            except ValueError as e:
                self.login_berichten.put(("fout", (str(e), True)))
            except OSError as e:
                self.login_berichten.put(("fout", (str(e), False)))
            else:
                self.login_berichten.put(("ok", None))

        threading.Thread(target=login_uitvoeren, daemon=True).start()

    def _verwerk_login(self):
        if not self.win.winfo_exists():
            return
        self._na_login = None
        while True:
            try:
                soort, data = self.login_berichten.get_nowait()
            except queue.Empty:
                break
            if soort == "ok":
                self.login_bezig = False
                self.mitm_wachtwoord.set("")
                self.ingelogd_als.set(self.mitm_gebruiker.get().strip())
                self._historie.clear()
                self._toon("start")
            elif soort == "fout":
                self.login_bezig = False
                bericht, wis_gebruiker = data
                if bericht == "Credentials invalid.":
                    bericht = "Gebruikersnaam of wachtwoord is onjuist."
                if self.scherm is not None and self.scherm[0] == "login":
                    if self.cta_knop is not None:
                        self.cta_knop.configure(text="Inloggen", state="normal")
                    self._login_status(bericht, fout=True)
                self.mitm_wachtwoord.set("")
                if wis_gebruiker:
                    self.mitm_gebruiker.set("")
                    if self.login_gebruiker_entry is not None:
                        self.login_gebruiker_entry.focus_set()
                elif self.login_wachtwoord_entry is not None:
                    self.login_wachtwoord_entry.focus_set()
        self._plan("login")

    # -- startscherm: hub of Pico kiezen ------------------------------------
    def _bouw_start(self, parent):
        outer = ttk.Frame(parent, padding=(RAND_X, 24, RAND_X, 16))
        outer.pack(fill="both", expand=True)

        ingelogd = self.ingelogd_als.get().strip()
        kicker = "AEGIS onboarding" + (f"  ·  {ingelogd}" if ingelogd else "")
        ttk.Label(outer, text=kicker, style="Kicker.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Selecteer het apparaat om te koppelen.", style="Lead.TLabel", wraplength=WRAP_BREEDTE, justify="left").pack(anchor="w", pady=(2, 0))
        ttk.Label(outer, text="Kies hieronder wat je wilt instellen.", style="Copy.TLabel").pack(anchor="w", pady=(4, 16))

        houder = ttk.Frame(outer)
        houder.pack(fill="x")
        houder.columnconfigure(0, weight=1, uniform="start")
        houder.columnconfigure(1, weight=1, uniform="start")

        self._start_kaart(houder, 0, "DMZ hub", "Registreer de hub en stuur de config.", self.dmz_photo, self._start_hub)
        self._start_kaart(houder, 1, "Pico sensor", "Stuur wifi naar de Pico via bluetooth.", self.pico_photo, self._start_pico)

        ttk.Label(
            outer, text="Hub zoeken gaat vanzelf. Bluetooth is de reserve.",
            style="Small.TLabel", wraplength=WRAP_BREEDTE, justify="left",
        ).pack(anchor="w", pady=(14, 0))

    def _start_kaart(self, parent, kolom, titel, sub, photo, command):
        kaart = ttk.Frame(parent, style="Box.TFrame", padding=(12, 12), cursor="hand2")
        kaart.grid(row=0, column=kolom, sticky="nsew", padx=(0, 7) if kolom == 0 else (0, 0))
        widgets = [kaart]
        if photo is not None:
            beeld = ttk.Label(kaart, image=photo, cursor="hand2")
            beeld.image = photo
            beeld.pack(anchor="center", pady=(0, 8))
            widgets.append(beeld)
        titel_label = ttk.Label(kaart, text=titel, style="CardTitle.TLabel", cursor="hand2")
        titel_label.pack(anchor="center")
        sub_label = ttk.Label(kaart, text=sub, style="Small.TLabel", wraplength=170, justify="center", cursor="hand2")
        sub_label.pack(anchor="center", pady=(2, 0))
        widgets.extend([titel_label, sub_label])
        for widget in widgets:
            widget.bind("<Button-1>", lambda _e, cmd=command: cmd())

    def _start_hub(self):
        self._reset_dmz()
        self._historie.clear()
        self._toon("hub", HUB_EERSTE)

    def _start_pico(self):
        self._reset_pico()
        self._historie.clear()
        self._toon("pico", PICO_EERSTE)

    # -- de 20 ontworpen schermen als echte Tkinter-schermen -----------------
    def _bouw_wireframe(self, parent, p, idx):
        d = (PICO if p else HUB)[idx]
        t = d["type"]

        outer = ttk.Frame(parent, padding=(RAND_X, 20, RAND_X, 16))
        outer.pack(fill="both", expand=True)

        # Onderaan vastzetten: CTA en Terug.
        knoppen = ttk.Frame(outer)
        knoppen.pack(side="bottom", fill="x", pady=(14, 0))
        self.cta_knop = ttk.Button(knoppen, text=d["cta"], style="Accent.TButton", command=self._cta_klik)
        self.cta_knop.pack(fill="x")
        self.terug_knop = ttk.Button(knoppen, text="Terug", style="Link.Toolbutton", command=self._terug)
        self.terug_knop.pack(pady=(4, 0))

        # Voortgangsregel.
        totaal = 3 if p else 2
        kop = ttk.Frame(outer)
        kop.pack(fill="x")
        ttk.Label(kop, text="Pico" if p else "Hub", style="ProgressLabel.TLabel").pack(side="left")
        ttk.Progressbar(kop, orient="horizontal", mode="determinate", maximum=totaal, value=1).pack(
            side="left", fill="x", expand=True, padx=(10, 10), pady=(3, 0),
        )
        ttk.Label(kop, text=f"1 van {totaal}", style="ProgressCount.TLabel").pack(side="right")

        # Kicker, titel en uitleg.
        ttk.Label(outer, text="Pico sensor" if p else "DMZ hub", style="Kicker.TLabel").pack(anchor="w", pady=(14, 3))
        ttk.Label(outer, text=d["lead"], style="Lead.TLabel", wraplength=WRAP_BREEDTE, justify="left").pack(anchor="w")
        ttk.Label(outer, text=d["copy"], style="Copy.TLabel", wraplength=WRAP_BREEDTE, justify="left").pack(anchor="w", pady=(4, 0))

        self.status_var = tk.StringVar(value=self._begin_status("pico" if p else "hub", idx))

        body = ttk.Frame(outer)
        body.pack(fill="x", pady=(14, 0))

        if t == "start":
            self._icoon_box(body, "hub", "DMZ hub", "Laat de hub aan staan")
            self._veld(body, "Naam in AEGIS", self.apparaat_naam)
            self._status(body)
        elif t == "check":
            if p:
                stappen = [("Pico klaargezet", "Houd hem dichtbij"), ("Instelstand is klaar", "We zoeken vanzelf")]
            else:
                stappen = [("Hub staat aan", "Houd hem dichtbij"), ("Zelfde netwerk", "We zoeken vanzelf")]
            for i, (titel, sub) in enumerate(stappen, 1):
                self._stap(body, i, titel, sub)
            if not p:
                self._veld(body, "Sensornaam", self.apparaat_naam)
            self._status(body)
        elif t == "auto":
            self._box(body, "Netwerk zoeken", "Aanbevolen. Eerst proberen.", blauw=True)
            self._box(body, "Bluetooth", "Als zoeken niet lukt.")
            self._veld(body, "Naam in AEGIS", self.apparaat_naam)
            self._status(body)
        elif t == "steps":
            if p:
                stappen = [("Zet Pico in instelstand", "Houd hem dichtbij"), ("Vul wifi in", "Wij regelen dit"), ("Verbinding controleren", "Toont wanneer klaar")]
            else:
                stappen = [("Zoek de hub", "automatisch zoeken"), ("Instellingen sturen", "Wij regelen dit"), ("Verbinding controleren", "Toont wanneer klaar")]
            for i, (titel, sub) in enumerate(stappen, 1):
                self._stap(body, i, titel, sub)
        elif t == "name":
            self._veld(body, "Sensornaam", self.apparaat_naam)
            self._box(body, "Zichtbaar in AEGIS", "Verandert Bluetoothnaam niet." if p else "Bijvoorbeeld: Hal sensor")
            self._status(body)
        elif t == "found":
            self._icoon_box(body, "device", "PICO_setup_ble" if p else "DMZ hub", "Dichtbij" if p else "Op je netwerk", blauw=True)
            if p:
                self._veld(body, "Sensornaam", self.apparaat_naam)
            self._status(body)
        elif t == "explain":
            for i, titel in enumerate(("Hub registreren", "Instellingen sturen", "Verbinding controleren"), 1):
                self._stap(body, i, titel)
            self._status(body)
        elif t == "fallback":
            self._hub08_keuze = self._keuzes(
                body,
                [("Zoek netwerk", "Probeer eerst"), ("Bluetooth", "Gebruik indien nodig")],
                False, "0", on_kies=self._werk_knoppen_bij,
            )
            self._status(body)
        elif t == "timeline":
            for i, (titel, sub) in enumerate((("Zoek DMZ", "Netwerk zoeken"), ("Instellingen sturen", None), ("Bevestig gereed", None)), 1):
                self._stap(body, i, titel, sub)
            self._status(body)
        elif t == "place":
            self._keuzes(body, [("Hal", "Beneden"), ("Anders", "Vul een naam in")], True, "0")
            self._veld(body, "Hubnaam", self.apparaat_naam)
            self._status(body)
        elif t in ("wifi", "form"):
            self._veld(body, "Wifi naam", self.wifi_ssid)
            self._veld(body, "Wachtwoord", self.wifi_wachtwoord, geheim=True)
            self._veld(body, "Sensornaam", self.apparaat_naam)
            self._status(body)
        elif t == "pair":
            naam = self.apparaat_naam.get().strip() or "Pico sensor"
            self._icoon_box(body, "device", naam, "Pico sensor")
            self._veld(body, "Wifi naam", self.wifi_ssid)
            self._veld(body, "Wachtwoord", self.wifi_wachtwoord, geheim=True)
            self._status(body)
        elif t == "compact":
            self._veld(body, "Sensornaam", self.apparaat_naam)
            self._veld(body, "Wifi naam", self.wifi_ssid)
            self._veld(body, "Wachtwoord", self.wifi_wachtwoord, geheim=True)
            self._status(body)
        elif t == "trouble":
            self._box(body, "Controleer dit", ["Pico klaargezet", "Dichtbij", "In instelstand"])
            self._status(body)
        elif t == "success":
            self._box(body, "Wifi verstuurd", "De Pico maakt verbinding met het netwerk.", blauw=True)
            for i, titel in enumerate(("Bluetooth verbonden", "Wachten op Pico"), 1):
                self._stap(body, i, titel)
            self._status(body)
        else:
            self._status(body)

        self._werk_knoppen_bij()

    def _begin_status(self, flow, idx):
        data = (PICO if flow == "pico" else HUB)[idx]
        if flow == "hub":
            if idx == 8:
                return self.hub_status or data["status"]
            if idx == 5:
                if self.dmz_gevonden:
                    return "Gevonden op " + self.dmz_gevonden["ip"]
                return data["status"]
            if idx == 7:
                return self.hub_fallback_status or data["status"]
        else:
            if idx == 6:
                return self.pico_status_tekst or data["status"]
            if idx == 8:
                if self.pico_fout:
                    return "Wifi gegevens blijven staan.\n" + self.pico_fout
                return data["status"]
            if idx == 9:
                if self.pico_gelukt and self.pico_ip:
                    return "gelukt, pico ip " + self.pico_ip
                return data["status"]
        return data["status"]

    def _werk_scherm_bij(self):
        """Werk status en knoppen bij en stap automatisch door na een resultaat."""
        if not self.win.winfo_exists() or self.scherm is None:
            return
        flow, idx = self.scherm
        if flow == "hub" and idx == 8 and not self.dmz_verzonden:
            if self._hub_toon_fallback:
                self._hub_toon_fallback = False
                self._toon("hub", 7)
                return
            if (self.dmz_gevonden and self.dmz_config and self.dmz_provision_klaar
                    and not self.dmz_bezig and not self.dmz_zoekt):
                self._toon("hub", 5)
                return
            if (self.dmz_gezocht and not self.dmz_gevonden and not self.dmz_zoekt
                    and self.dmz_provision_klaar and not self.dmz_bezig):
                self._toon("hub", 7)
                return
        if self.status_var is not None and flow in ("hub", "pico"):
            nieuw = self._begin_status(flow, idx)
            if self.status_var.get() != nieuw:
                self.status_var.set(nieuw)
        self._werk_knoppen_bij()

    def _werk_knoppen_bij(self):
        if self.cta_knop is None or not self.cta_knop.winfo_exists() or self.scherm is None:
            return
        flow, idx = self.scherm
        if flow == "hub":
            data = HUB[idx]
            if idx == 8:
                if self.dmz_verzonden:
                    self.cta_knop.configure(text="Afronden", state="normal")
                elif self.dmz_bezig or self.dmz_zoekt:
                    self.cta_knop.configure(text="Bezig...", state="disabled")
                elif (self.dmz_provision_fout and not self.dmz_provision_klaar) or (self.hub_fout and not self.dmz_hub):
                    self.cta_knop.configure(text="Opnieuw proberen", state="normal")
                else:
                    self.cta_knop.configure(text="Bezig...", state="disabled")
            elif idx == 5:
                if self.dmz_verzonden:
                    self.cta_knop.configure(text="Afronden", state="normal")
                elif (self.dmz_bezig or self.dmz_zoekt
                        or not (self.dmz_gevonden and self.dmz_config and self.dmz_provision_klaar)):
                    self.cta_knop.configure(text="Bezig...", state="disabled")
                else:
                    self.cta_knop.configure(text=data["cta"], state="normal")
            elif idx == 7:
                keuze = self._hub08_keuze.get() if self._hub08_keuze is not None else "0"
                if self.dmz_bezig or self.dmz_zoekt:
                    self.cta_knop.configure(text="Bezig...", state="disabled")
                elif keuze == "1":
                    self.cta_knop.configure(text="Verstuur via bluetooth", state="normal" if self.dmz_config else "disabled")
                else:
                    self.cta_knop.configure(text=data["cta"], state="normal")
            else:
                self.cta_knop.configure(text=data["cta"], state="normal")
        elif flow == "pico":
            data = PICO[idx]
            if idx in (6, 8) and self.pico_bezig:
                self.cta_knop.configure(text="Bezig...", state="disabled")
            else:
                self.cta_knop.configure(text=data["cta"], state="normal")

    # -- bouwstenen voor de schermen ----------------------------------------
    def _veld(self, parent, label, variabele, geheim=False):
        kader = ttk.Frame(parent)
        kader.pack(fill="x", pady=(0, 8))
        ttk.Label(kader, text=label, style="FieldLabel.TLabel").pack(anchor="w", pady=(0, 2))
        entry = ttk.Entry(kader, textvariable=variabele, show="*" if geheim else "")
        entry.pack(fill="x")
        return entry

    def _box(self, parent, titel, small=None, blauw=False):
        box = ttk.Frame(parent, style="BlueBox.TFrame" if blauw else "Box.TFrame", padding=(12, 8))
        box.pack(fill="x", pady=(0, 8))
        ttk.Label(box, text=titel, style="BoxTitle.TLabel").pack(anchor="w")
        if small:
            for regel in ([small] if isinstance(small, str) else small):
                ttk.Label(box, text=regel, style="Small.TLabel").pack(anchor="w")
        return box

    def _icoon_box(self, parent, soort, titel, small, blauw=False):
        rij = ttk.Frame(parent)
        rij.pack(fill="x", pady=(0, 8))
        icoon = _icoon(rij, soort)
        icoon.pack(side="left", anchor="n")
        box = ttk.Frame(rij, style="BlueBox.TFrame" if blauw else "Box.TFrame", padding=(12, 8))
        box.pack(side="left", fill="x", expand=True, padx=(8, 0))
        ttk.Label(box, text=titel, style="BoxTitle.TLabel").pack(anchor="w")
        ttk.Label(box, text=small, style="Small.TLabel").pack(anchor="w")
        return box

    def _stap(self, parent, nummer, titel, sub=None):
        rij = ttk.Frame(parent, style="Step.TFrame", padding=(12, 7))
        rij.pack(fill="x", pady=(0, 6))
        badge = tk.Canvas(rij, width=24, height=24, bg="white", highlightthickness=0)
        badge.create_oval(2, 2, 22, 22, fill="#eaf4ff", outline="")
        badge.create_text(12, 12, text=str(nummer), fill=ACCENT, font=("Segoe UI", 8))
        badge.pack(side="left", padx=(0, 10))
        tekst = ttk.Frame(rij)
        tekst.pack(side="left", fill="x", expand=True)
        ttk.Label(tekst, text=titel, style="StepTitle.TLabel").pack(anchor="w")
        if sub:
            ttk.Label(tekst, text=sub, style="Small.TLabel").pack(anchor="w")
        return rij

    def _status(self, parent):
        label = ttk.Label(
            parent, textvariable=self.status_var, style="Status.TLabel",
            wraplength=WRAP_BREEDTE - 20, justify="left", anchor="w",
        )
        label.pack(fill="x", pady=(1, 0))
        return label

    def _keuzes(self, parent, opties, naast_elkaar, standaard, on_kies=None):
        houder = ttk.Frame(parent)
        houder.pack(fill="x", pady=(0, 8))
        houder.columnconfigure(0, weight=1, uniform="keuze")
        houder.columnconfigure(1, weight=1, uniform="keuze")
        var = tk.StringVar(value=standaard)
        for i, (titel, sub) in enumerate(opties):
            kaart = KeuzeKaart(houder, var, str(i), titel, sub, on_kies=on_kies)
            if naast_elkaar:
                kaart.grid(row=0, column=i, sticky="nsew", padx=(0, 7) if i == 0 else (0, 0))
            else:
                kaart.pack(fill="x", pady=(0, 6))
        return var

    # -- knoppen -------------------------------------------------------------
    def _cta_klik(self):
        if self.scherm is None:
            return
        flow, idx = self.scherm
        if flow == "hub":
            self._hub_cta(idx)
        elif flow == "pico":
            self._pico_cta(idx)

    def _hub_cta(self, idx):
        if idx == 3: # HUB 04: drie stappen
            self._toon("hub", 9, push=True)
        elif idx == 9: # HUB 10: kies een plek
            if self._naam_ok():
                self._toon("hub", 4, push=True)
        elif idx == 4: # HUB 05: duidelijke naam
            if self._naam_ok():
                self._toon("hub", 1, push=True)
        elif idx == 1: # HUB 02: korte controle
            if self._naam_ok():
                self._toon("hub", 6, push=True)
        elif idx == 6: # HUB 07: geen bestanden
            self._toon("hub", 2, push=True)
        elif idx == 2: # HUB 03: eerst automatisch
            self._toon("hub", 0, push=True)
        elif idx == 0: # HUB 01: zoek mijn hub
            self._hub_starten()
        elif idx == 8: # HUB 09: hub klaarmaken (voortgang)
            if self.dmz_verzonden:
                self._hub_afronden()
            elif self.dmz_bezig or self.dmz_zoekt:
                return
            elif self.dmz_provision_fout and not self.dmz_provision_klaar:
                self._provision_opnieuw()
            elif self.hub_fout and not self.dmz_hub:
                self._hub_retry_na_fout()
        elif idx == 5: # HUB 06: hub gevonden
            if self.dmz_verzonden:
                self._hub_afronden()
            else:
                self._hub_stuur_netwerk()
        elif idx == 7: # HUB 08: hub niet gevonden (fallback)
            self._hub_fallback_cta()

    def _pico_cta(self, idx):
        if idx == 0: # PICO 01: drie korte stappen
            self._toon("pico", 1, push=True)
        elif idx == 1: # PICO 02: klaarzetten
            self._toon("pico", 3, push=True)
        elif idx == 3: # PICO 04: we vonden je Pico
            self._toon("pico", 5, push=True)
        elif idx == 5: # PICO 06: naam per ruimte
            if self._pico_velden_ok(met_naam=True, alleen_naam=True):
                self._toon("pico", 2, push=True)
        elif idx == 2: # PICO 03: vul wifi in
            if self._pico_velden_ok(met_naam=True):
                self._toon("pico", 4, push=True)
        elif idx == 4: # PICO 05: wifi gegevens
            if self._pico_velden_ok(met_naam=True):
                self._toon("pico", 7, push=True)
        elif idx == 7: # PICO 08: kort formulier
            if self._pico_velden_ok(met_naam=True):
                self.pico_fout = None
                self.pico_status_tekst = ""
                self._toon("pico", 6, push=True)
        elif idx == 6: # PICO 07: verbinden met je Pico
            if self.pico_bezig:
                return
            if self._pico_velden_ok(met_naam=True):
                self._pico_start_thread()
                self._werk_scherm_bij()
        elif idx == 8: # PICO 09: opnieuw proberen
            if self.pico_bezig:
                return
            if self._pico_velden_ok(met_naam=False):
                self.pico_fout = None
                self.pico_status_tekst = "bezig met bluetooth..."
                self._pico_start_thread()
                self._toon("pico", 6)
        elif idx == 9: # PICO 10: klaar
            self._pico_afronden()

    def _terug(self):
        if self.scherm is None:
            return
        flow = self.scherm[0]
        if flow == "hub":
            if self.dmz_bezig or self.dmz_zoekt:
                messagebox.showwarning("bezig", "wacht tot de onboarding klaar is", parent=self.win)
                return
            if self.dmz_hub and not self.dmz_verzonden:
                if not messagebox.askyesno("hubtoken", token_kwijt, parent=self.win):
                    return
                self._reset_dmz()
                self._historie.clear()
                self._toon("start")
                return
            if self.dmz_verzonden:
                self._reset_dmz()
                self._historie.clear()
                self._toon("start")
                return
            if self.hub_gestart:
                self._reset_dmz()
            if self._historie:
                vorige = self._historie.pop()
                self._toon(vorige[0], vorige[1])
            else:
                self._toon("start")
        elif flow == "pico":
            if self.pico_bezig:
                messagebox.showwarning("bezig", "wacht tot de onboarding klaar is", parent=self.win)
                return
            if self.pico_gelukt:
                self._reset_pico()
                self._historie.clear()
                self._toon("start")
                return
            if self._historie:
                vorige = self._historie.pop()
                self._toon(vorige[0], vorige[1])
            else:
                self._toon("start")

    # -- invoer controleren --------------------------------------------------
    def _naam_ok(self):
        if not self.apparaat_naam.get().strip():
            messagebox.showwarning("mis", "vul een apparaat naam in", parent=self.win)
            return False
        return True

    def _pico_velden_ok(self, met_naam=True, alleen_naam=False):
        ontbreekt = []
        if met_naam and not self.apparaat_naam.get().strip():
            ontbreekt.append("sensornaam")
        if alleen_naam:
            if ontbreekt:
                messagebox.showwarning("mis", "vul een sensornaam in", parent=self.win)
                return False
            return True
        if not self.pico_naam.get().strip():
            ontbreekt.append("pico naam")
        if not self.wifi_ssid.get().strip():
            ontbreekt.append("wifi naam")
        if not self.wifi_wachtwoord.get():
            ontbreekt.append("wachtwoord")
        if ontbreekt:
            messagebox.showwarning("mis", "vul in: " + ", ".join(ontbreekt), parent=self.win)
            return False
        return True

    def _leeg_queue(self, q):
        while True:
            try:
                q.get_nowait()
            except queue.Empty:
                break

    def _reset_dmz(self):
        self.dmz_bezig = False
        self.dmz_hub = None
        self.dmz_config = None
        self.dmz_verzonden = False
        self.dmz_gevonden = None
        self.dmz_zoekt = False
        self.dmz_gezocht = False
        self.dmz_provision_klaar = False
        self.dmz_provision_fout = None
        self.hub_gestart = False
        self.hub_status = ""
        self.hub_fallback_status = ""
        self.hub_fout = None
        self._hub_toon_fallback = False
        self._leeg_queue(self.dmz_berichten)

    def _reset_pico(self):
        self.pico_bezig = False
        self.pico_gelukt = False
        self.pico_fout = None
        self.pico_ip = ""
        self.pico_status_tekst = ""
        self._leeg_queue(self.pico_berichten)

    # -- DMZ hub: echte acties ----------------------------------------------
    def _hub_starten(self):
        if self.dmz_bezig or self.dmz_zoekt:
            return
        if not mitm.user_token: # token komt uit de login van main.py of dit venster
            messagebox.showwarning("login", "log eerst in", parent=self.win)
            self._toon("login")
            return
        if not self._naam_ok():
            return

        self._reset_dmz()
        self.hub_gestart = True
        self._start_hub_onboarding()
        self._zoek_dmz() # meteen zoeken zodra de hub-start is ingedrukt
        self._toon("hub", 8, push=True)

    def _start_hub_onboarding(self):
        if self.dmz_bezig:
            return False
        if not mitm.user_token:
            messagebox.showwarning("login", "log eerst in", parent=self.win)
            return False
        apparaat = self.apparaat_naam.get().strip()
        if not apparaat:
            messagebox.showwarning("mis", "vul een apparaat naam in", parent=self.win)
            return False
        self.dmz_bezig = True
        self.dmz_provision_klaar = False
        self.dmz_provision_fout = None
        self.hub_fout = None
        self.hub_status = "bezig met hub registreren..."
        threading.Thread(target=self._dmz_onboarden, args=(apparaat,), daemon=True).start()
        return True

    def _dmz_onboarden(self, apparaat):
        try:
            hub = mitm.register_hub() # gebruikt het user token uit de login
            config = onboarding.maak_dmz_config(hub["token"], apparaat) # mqtt gegevens van de pi blijven daar, de dmz vult ze zelf aan
            self.dmz_berichten.put(("hub", (hub, config))) # token vanaf hier in het geheugen, niet meer kwijt

            try:
                onboarding.provision_pico(hub["token"], apparaat)
                self.dmz_berichten.put(("provision_ok", None))
            except Exception as e:
                self.dmz_berichten.put(("provision_fout", str(e)))
        except Exception as e:
            self.dmz_berichten.put(("fout", str(e)))

    def _provision_opnieuw(self):
        if self.dmz_bezig or not self.dmz_hub or not self.dmz_config:
            return
        self.dmz_bezig = True
        self.dmz_provision_fout = None
        self.hub_fout = None
        self.hub_status = "pico opnieuw provisionen..."
        threading.Thread(
            target=self._provision_pico,
            args=(self.dmz_hub["token"], self.dmz_config["apparaat"]),
            daemon=True,
        ).start()
        self._werk_scherm_bij()

    def _provision_pico(self, token, apparaat):
        try:
            onboarding.provision_pico(token, apparaat)
            self.dmz_berichten.put(("provision_ok", None))
        except Exception as e:
            self.dmz_berichten.put(("provision_fout", str(e)))

    def _zoek_dmz(self):
        if self.dmz_zoekt:
            return False
        self.dmz_zoekt = True
        self.dmz_gevonden = None
        self.dmz_gezocht = False
        self.hub_fallback_status = ""
        self._hub_toon_fallback = False
        self.hub_status = "DMZ zoeken op het netwerk..."

        def zoek_uitvoeren():
            try:
                gevonden = onboarding.zoek_dmz_netwerk()
                self.dmz_berichten.put(("netwerk", gevonden))
            except Exception as e:
                self.dmz_berichten.put(("netwerk_fout", str(e)))

        threading.Thread(target=zoek_uitvoeren, daemon=True).start()
        return True

    def _hub_stuur_netwerk(self):
        if self.dmz_bezig or self.dmz_zoekt:
            return
        if not self.dmz_gevonden or not self.dmz_config:
            return
        dmz = self.dmz_gevonden
        config = self.dmz_config
        self.dmz_bezig = True
        self.hub_fallback_status = ""
        self.hub_status = "config sturen naar " + dmz["ip"] + "..."

        def stuur_uitvoeren():
            try:
                apparaat = onboarding.stuur_dmz_config(dmz, config)
                self.dmz_berichten.put(("verzonden", ("netwerk", apparaat)))
            except Exception as e:
                self.dmz_berichten.put(("verstuur_fout", str(e)))

        threading.Thread(target=stuur_uitvoeren, daemon=True).start()
        if self.scherm == ("hub", 8):
            self._werk_scherm_bij()
        else:
            self._toon("hub", 8, push=True)

    def _stuur_bluetooth(self):
        if self.dmz_bezig or self.dmz_zoekt:
            return False
        if not self.dmz_config:
            messagebox.showwarning("dmz", "registreer eerst de hub", parent=self.win)
            return False
        config = self.dmz_config
        self.dmz_bezig = True
        self.hub_fallback_status = ""
        self.hub_status = "DMZ zoeken via bluetooth..."

        def bluetooth_uitvoeren():
            try:
                apparaat = onboarding.stuur_dmz_config_ble(
                    config,
                    log=lambda tekst: self.dmz_berichten.put(("bt_log", tekst)),
                )
                self.dmz_berichten.put(("verzonden", ("bluetooth", apparaat)))
            except Exception as e:
                self.dmz_berichten.put(("verstuur_fout", str(e)))

        threading.Thread(target=bluetooth_uitvoeren, daemon=True).start()
        return True

    def _hub_fallback_cta(self):
        if self.dmz_bezig or self.dmz_zoekt:
            return
        keuze = self._hub08_keuze.get() if self._hub08_keuze is not None else "0"
        if keuze == "1":
            if self._stuur_bluetooth():
                self._toon("hub", 8)
        else:
            if self._zoek_dmz():
                self._toon("hub", 8)

    def _hub_retry_na_fout(self):
        if self.dmz_bezig or self.dmz_zoekt:
            return
        self._reset_dmz()
        if self._historie and self._historie[-1] == ("hub", 0):
            self._historie.pop()
        self._toon("hub", 0)

    def _hub_afronden(self):
        if self.dmz_bezig or self.dmz_zoekt:
            return
        self._reset_dmz()
        self._historie.clear()
        self._toon("start")

    def _verwerk_dmz_bericht(self, soort, data):
        if soort == "netwerk":
            self.dmz_zoekt = False
            self.dmz_gezocht = True
            self.dmz_gevonden = data
            if data:
                netwerk_status = "DMZ gevonden op " + data["ip"]
                fallback_status = ""
            else:
                netwerk_status = "Geen DMZ op het netwerk gevonden. Gebruik netwerk opnieuw of bluetooth."
                fallback_status = "Geen DMZ op het netwerk gevonden."
            self.hub_fallback_status = fallback_status
            # Laat een eerdere foutmelding staan tot de gebruiker opnieuw probeert.
            registratie_mislukt = self.hub_fout and not self.dmz_hub
            provision_mislukt = self.dmz_provision_fout and not self.dmz_provision_klaar
            if not (registratie_mislukt or provision_mislukt):
                self.hub_status = netwerk_status
        elif soort == "netwerk_fout":
            self.dmz_zoekt = False
            self.dmz_gezocht = True
            self.dmz_gevonden = None
            netwerk_status = "Netwerk zoeken mislukt: " + data
            self.hub_fallback_status = netwerk_status
            registratie_mislukt = self.hub_fout and not self.dmz_hub
            provision_mislukt = self.dmz_provision_fout and not self.dmz_provision_klaar
            if not (registratie_mislukt or provision_mislukt):
                self.hub_status = netwerk_status
        elif soort == "hub":
            self.dmz_hub, self.dmz_config = data
            self.hub_status = "Gateway ID: " + self.dmz_hub["gateway_id"] + "\nhub geregistreerd, pico provisionen..."
        elif soort == "provision_ok":
            self.dmz_bezig = False
            self.dmz_provision_klaar = True
            self.dmz_provision_fout = None
            self.hub_status = "Gateway ID: " + self.dmz_hub["gateway_id"] + "\npico geprovisioneerd."
        elif soort == "provision_fout":
            self.dmz_bezig = False
            self.dmz_provision_klaar = False
            self.dmz_provision_fout = data
            self.hub_status = "Gateway ID: " + self.dmz_hub["gateway_id"] + "\npico provisionen mislukte: " + data
            messagebox.showwarning("pico provisionen", data, parent=self.win)
        elif soort == "fout":
            self.dmz_bezig = False
            self.hub_fout = data
            self.hub_status = "mislukt: " + data
            messagebox.showerror("onboarding mislukt", data, parent=self.win)
        elif soort == "bt_log":
            self.hub_status = data
        elif soort == "verzonden":
            route, apparaat = data
            self.dmz_bezig = False
            self.dmz_verzonden = True
            self.hub_fout = None
            if route == "netwerk":
                ip = self.dmz_gevonden["ip"] if self.dmz_gevonden else "?"
                self.hub_status = "config verstuurd naar " + ip + " (" + apparaat + "). De DMZ herstart zelf."
            else:
                self.hub_status = "config via bluetooth verstuurd (" + apparaat + "). De DMZ herstart zelf."
            self.hub_fallback_status = ""
            self.toon_deploy_succes()
        elif soort == "verstuur_fout":
            self.dmz_bezig = False
            self.hub_status = "config sturen mislukt: " + data
            self.hub_fallback_status = "config sturen mislukt: " + data
            self._hub_toon_fallback = True
            messagebox.showerror("config sturen", data, parent=self.win)

    def _verwerk_dmz(self):
        if not self.win.winfo_exists():
            return
        self._na_dmz = None
        while True:
            try:
                soort, data = self.dmz_berichten.get_nowait()
            except queue.Empty:
                break
            self._verwerk_dmz_bericht(soort, data)
        self._werk_scherm_bij()
        self._plan("dmz")

    # -- Pico sensor: echte acties ------------------------------------------
    def _pico_start_thread(self):
        naam = self.pico_naam.get().strip()
        ssid = self.wifi_ssid.get()
        wachtwoord = self.wifi_wachtwoord.get()
        self.pico_bezig = True
        self.pico_gelukt = False
        self.pico_fout = None
        self.pico_ip = ""
        self.pico_status_tekst = "bezig met bluetooth..."
        threading.Thread(target=self._pico_onboarden, args=(naam, ssid, wachtwoord), daemon=True).start()

    def _pico_onboarden(self, naam, ssid, wachtwoord):
        try:
            ip = onboarding.onboard_pico(
                naam, ssid, wachtwoord,
                log=lambda tekst: self.pico_berichten.put(("log", tekst)),
            )
            self.pico_berichten.put(("klaar", ip))
        except Exception as e:
            self.pico_berichten.put(("fout", str(e)))

    def _pico_afronden(self):
        if self.pico_bezig:
            return
        self._reset_pico()
        self._historie.clear()
        self._toon("start")

    def _verwerk_pico(self):
        if not self.win.winfo_exists():
            return
        self._na_pico = None
        while True:
            try:
                soort, data = self.pico_berichten.get_nowait()
            except queue.Empty:
                break
            if soort == "log":
                self.pico_status_tekst = data
            elif soort == "klaar":
                self.pico_bezig = False
                self.pico_gelukt = True
                self.pico_fout = None
                self.pico_ip = data
                self.pico_status_tekst = "gelukt, pico ip " + data
                self.wifi_wachtwoord.set("") # wachtwoord uit het venster
                self._toon("pico", 9)
                messagebox.showinfo("klaar", "pico zit op wifi, ip " + data, parent=self.win)
            elif soort == "fout":
                self.pico_bezig = False
                self.pico_fout = data
                self.pico_status_tekst = "mislukt: " + data
                self._toon("pico", 8)
                messagebox.showerror("mislukt", data, parent=self.win)
        self._werk_scherm_bij()
        self._plan("pico")

    # -- deployment-animatie -------------------------------------------------
    def toon_deploy_succes(self):
        oud = getattr(self.win, "deploy_venster", None)
        if oud is not None and oud.winfo_exists():
            oud.lift()
            return

        venster = tk.Toplevel(self.win)
        venster.title("Deployment geslaagd")
        venster.resizable(False, False)
        venster.transient(self.win)
        self.win.deploy_venster = venster

        ttk.Label(venster, text="Deployment geslaagd", font=("Segoe UI", 16, "bold")).pack(pady=(18, 2))
        ttk.Label(venster, text="De config is naar de DMZ gestuurd.").pack(pady=(0, 8))

        na_id = [None]

        def annuleer():
            if na_id[0] is not None:
                try:
                    venster.after_cancel(na_id[0])
                except tk.TclError:
                    pass
                na_id[0] = None

        def plan(vertraging, func):
            annuleer()

            def run():
                na_id[0] = None
                if venster.winfo_exists():
                    func()

            na_id[0] = venster.after(vertraging, run)

        def sluit():
            annuleer()
            self.win.deploy_venster = None
            try:
                venster.grab_release()
            except tk.TclError:
                pass
            venster.destroy()

        venster.bind(
            "<Destroy>",
            lambda e: annuleer() if e.widget is venster else None,
            add="+",
        )

        knop = ttk.Button(venster, text="Sluiten", command=sluit, style="TButton") # laat het azure ttk thema de knop tekenen

        beeld = ttk.Label(venster)
        beeld.pack()

        frames = []
        try:
            gif = Image.open(DEPLOY_AFBEELDING)
            for i in range(getattr(gif, "n_frames", 1)):
                gif.seek(i)
                frame = gif.convert("RGBA")
                frame.thumbnail((280, 280), Image.Resampling.LANCZOS)
                frames.append((ImageTk.PhotoImage(frame, master=venster), gif.info.get("duration", 60)))
        except (OSError, ValueError) as e:
            ttk.Label(venster, text="animatie laden mislukte: " + str(e)).pack(pady=40)

        def toon_knop():
            if not venster.winfo_exists():
                return
            knop.pack(side="bottom", fill="x", padx=80, pady=(4, 18))
            knop.focus_set()

        def toon_frame(index):
            if not venster.winfo_exists():
                return
            frame, duur = frames[index]
            beeld.configure(image=frame)
            beeld.image = frame # tkinter ruimt t plaatje anders op
            if index == len(frames) - 1:
                plan(250, toon_knop) # laatste frame blijft staan
            else:
                plan(max(20, duur), lambda: toon_frame(index + 1))

        breedte, hoogte = 400, 450
        x = self.win.winfo_rootx() + (self.win.winfo_width() - breedte) // 2
        y = self.win.winfo_rooty() + (self.win.winfo_height() - hoogte) // 2
        venster.geometry(f"{breedte}x{hoogte}+{max(x, 0)}+{max(y, 0)}")
        venster.protocol("WM_DELETE_WINDOW", sluit)
        venster.bind("<Escape>", lambda _e: sluit())
        venster.update_idletasks()
        try:
            venster.grab_set()
        except tk.TclError:
            pass
        if frames:
            toon_frame(0)
        else:
            toon_knop()

    # -- sluiten en API voor main.py ----------------------------------------
    def sluit_reden(self):
        # de hoofdapp mag niet stilletjes dichtgaan als het hubtoken nog niet naar de dmz is
        if self.dmz_bezig or self.pico_bezig:
            return "wacht tot de onboarding klaar is"
        if self.dmz_hub and not self.dmz_verzonden:
            return "stuur eerst de config naar de DMZ, anders ben je het hubtoken kwijt"
        return ""

    def sluit_app(self):
        if self.dmz_bezig or self.pico_bezig:
            messagebox.showwarning("bezig", "wacht tot de onboarding klaar is", parent=self.win)
            return
        if self.dmz_hub and not self.dmz_verzonden:
            if not messagebox.askyesno("hubtoken", token_kwijt, parent=self.win):
                return
        self._stop_polls()
        self.win.destroy()


def open_onboarding(parent=None, gebruikersnaam=""):
    app = OnboardingApp(parent, gebruikersnaam)
    if parent is None:
        app.win.mainloop()
        return None
    return app.win


if __name__ == "__main__":
    open_onboarding()

