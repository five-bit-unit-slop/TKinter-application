import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from PIL import Image, ImageTk

import mitm
import onboarding

#vars
map_van_app = os.path.dirname(os.path.abspath(__file__))
thema_bestand = os.path.join(map_van_app, "azure.tcl")
ico_bestand = os.path.join(map_van_app, "aegis.ico")
dmz_afbeelding = os.path.join(map_van_app, "assets", "onboarding", "DMZ.png")
pico_afbeelding = os.path.join(map_van_app, "assets", "onboarding", "PICO.png")

dmz_bezig = False
pico_bezig = False
dmz_hub = None
dmz_config = None
dmz_opgeslagen = False

token_kwijt = "De hub is aangemaakt, maar config.json is nog niet opgeslagen.\nHet hubtoken kan je daarna niet meer terughalen. Toch doorgaan?"

def open_onboarding(parent=None, gebruikersnaam=""):
    global dmz_bezig, pico_bezig, dmz_hub, dmz_config, dmz_opgeslagen

    dmz_bezig = False
    pico_bezig = False
    dmz_hub = None
    dmz_config = None
    dmz_opgeslagen = False
    dmz_berichten = queue.Queue()
    pico_berichten = queue.Queue()

    if parent is None:
        root = tk.Tk()
        root.tk.call("source", thema_bestand)
        root.tk.call("set_theme", "light")
    else:
        root = tk.Toplevel(parent)

    root.title("AEGIS Onboarding")
    root.geometry("640x480")
    root.resizable(False, False)

    if os.name == "nt":
        root.iconbitmap(ico_bestand)

    def laad_afbeelding(bestand):
        afbeelding = Image.open(bestand).convert("RGBA")
        bbox = afbeelding.getchannel("A").getbbox() # transparante rand eraf snijden
        if bbox:
            afbeelding = afbeelding.crop(bbox)
        afbeelding = afbeelding.convert("RGBa") # premultiplied schalen, anders krijg je een witte rand
        afbeelding.thumbnail((220, 180), Image.Resampling.LANCZOS)
        afbeelding = afbeelding.convert("RGBA")
        canvas = Image.new("RGBA", (240, 190), (255, 255, 255, 0)) # transparant, buttonskleur komt erdoor
        canvas.alpha_composite(afbeelding, ((240 - afbeelding.width) // 2, (190 - afbeelding.height) // 2))
        return ImageTk.PhotoImage(canvas)

    dmz_photo = laad_afbeelding(dmz_afbeelding)
    pico_photo = laad_afbeelding(pico_afbeelding)
    root.dmz_photo = dmz_photo # anders ruimt tkinter de plaatjes op zodra open_onboarding klaar is
    root.pico_photo = pico_photo

    start_frame = ttk.Frame(root)
    login_frame = ttk.Frame(root)
    dmz_frame = ttk.Frame(root)
    pico_frame = ttk.Frame(root)

    mitm_gebruiker = tk.StringVar()
    mitm_wachtwoord = tk.StringVar()
    ingelogd_als = tk.StringVar()
    apparaat_naam = tk.StringVar(value="pico-001")

    pico_naam = tk.StringVar(value="PICO_setup_ble")
    wifi_ssid = tk.StringVar()
    wifi_wachtwoord = tk.StringVar()

    #functions
    def toon_login():
        start_frame.pack_forget()
        dmz_frame.pack_forget()
        pico_frame.pack_forget()
        login_frame.pack(fill="both", expand=True)


    def toon_start():
        login_frame.pack_forget()
        dmz_frame.pack_forget()
        pico_frame.pack_forget()
        start_frame.pack(fill="both", expand=True)


    def toon_dmz():
        dmz_login_label.configure(text="Ingelogd als " + ingelogd_als.get())
        start_frame.pack_forget()
        login_frame.pack_forget()
        pico_frame.pack_forget()
        dmz_frame.pack(fill="both", expand=True, padx=25, pady=15)


    def toon_pico():
        start_frame.pack_forget()
        login_frame.pack_forget()
        dmz_frame.pack_forget()
        pico_frame.pack(fill="both", expand=True, padx=25, pady=15)


    def inloggen():
        gebruiker = mitm_gebruiker.get().strip()
        wachtwoord = mitm_wachtwoord.get()

        if not gebruiker or not wachtwoord:
            login_fout.configure(text="Vul een gebruikersnaam en wachtwoord in.")
            return

        login_knop.configure(state="disabled")
        login_fout.configure(text="Bezig met inloggen...")

        def login_uitvoeren():
            try:
                mitm.login(gebruiker, wachtwoord)
            except ValueError as e:
                bericht = str(e)
                root.after(0, lambda bericht=bericht: login_mislukt(bericht, True))
            except OSError as e:
                bericht = str(e)
                root.after(0, lambda bericht=bericht: login_mislukt(bericht, False))
            else:
                root.after(0, login_gelukt)

        threading.Thread(target=login_uitvoeren, daemon=True).start()


    def login_gelukt():
        login_knop.configure(state="normal")
        login_fout.configure(text="")
        mitm_wachtwoord.set("") # wachtwoord uit het venster, token blijft in mitm.py
        ingelogd_als.set(mitm_gebruiker.get().strip())
        start_login_label.configure(text="Ingelogd als " + ingelogd_als.get())
        toon_start()


    def login_mislukt(bericht, wis_gebruiker):
        login_knop.configure(state="normal")

        if bericht == "Credentials invalid.":
            bericht = "Gebruikersnaam of wachtwoord is onjuist."

        login_fout.configure(text=bericht)
        mitm_wachtwoord.set("")

        if wis_gebruiker:
            mitm_gebruiker.set("")


    def start_dmz():
        global dmz_bezig

        if dmz_bezig:
            return

        if not mitm.user_token: # token komt uit de login hierboven
            messagebox.showwarning("login", "log eerst in")
            toon_login()
            return

        apparaat = apparaat_naam.get().strip()

        if not apparaat:
            messagebox.showwarning("mis", "vul een apparaat naam in")
            return

        dmz_bezig = True
        dmz_knop.configure(state="disabled")
        dmz_save_knop.configure(state="disabled")
        dmz_provision_knop.configure(state="disabled")
        dmz_status.configure(text="bezig met hub registreren...")

        thread = threading.Thread(target=dmz_onboarden, args=(apparaat,), daemon=True)
        thread.start()


    def dmz_onboarden(apparaat):
        try:
            hub = mitm.register_hub() # gebruikt het user token uit de login
            config = onboarding.maak_dmz_config(hub["token"], apparaat) # mqtt gegevens vult config_import.py op de pi in
            dmz_berichten.put(("hub", (hub, config))) # token vanaf hier in het geheugen, niet meer kwijt

            try:
                onboarding.provision_pico(hub["token"], apparaat)
                dmz_berichten.put(("provision_ok", None))
            except Exception as e:
                dmz_berichten.put(("provision_fout", str(e)))
        except Exception as e:
            dmz_berichten.put(("fout", str(e)))


    def provision_opnieuw():
        global dmz_bezig

        if dmz_bezig or not dmz_hub or not dmz_config:
            return

        dmz_bezig = True
        dmz_provision_knop.configure(state="disabled")
        dmz_status.configure(text="pico opnieuw provisionen...")

        thread = threading.Thread(target=provision_pico, args=(dmz_hub["token"], dmz_config["apparaat"]), daemon=True)
        thread.start()


    def provision_pico(token, apparaat):
        try:
            onboarding.provision_pico(token, apparaat)
            dmz_berichten.put(("provision_ok", None))
        except Exception as e:
            dmz_berichten.put(("provision_fout", str(e)))


    def dmz_verwerk():
        global dmz_bezig, dmz_hub, dmz_config

        if not root.winfo_exists():
            return

        while True:
            try:
                soort, data = dmz_berichten.get_nowait()
            except queue.Empty:
                break

            if soort == "hub":
                dmz_hub, dmz_config = data
                dmz_status.configure(text="Gateway ID: " + dmz_hub["gateway_id"] + "\nhub geregistreerd, pico provisionen...")
                dmz_save_knop.configure(state="normal")
            elif soort == "provision_ok":
                dmz_bezig = False
                dmz_provision_knop.pack_forget()
                dmz_status.configure(text="Gateway ID: " + dmz_hub["gateway_id"] + "\nklaar, sla config.json op en zet hem op de DMZ. Pico wifi doe je via PICO SENSOR.")
            elif soort == "provision_fout":
                dmz_bezig = False
                dmz_provision_knop.configure(state="normal")
                dmz_provision_knop.pack(fill="x", padx=100, pady=3, before=dmz_bottom)
                dmz_status.configure(text="Gateway ID: " + dmz_hub["gateway_id"] + "\nhub is klaar, maar pico provisionen mislukte: " + data)
                messagebox.showwarning("pico provisionen", data)
            elif soort == "fout":
                dmz_bezig = False
                dmz_knop.configure(state="normal")
                dmz_status.configure(text="mislukt: " + data)
                messagebox.showerror("onboarding mislukt", data)

        root.after(100, dmz_verwerk)


    def dmz_opslaan():
        global dmz_opgeslagen

        if not dmz_config:
            return

        bestand = filedialog.asksaveasfilename(title="DMZ config opslaan", defaultextension=".json", initialfile="config.nieuw.json", filetypes=[("JSON", "*.json"), ("Alle bestanden", "*.*")])

        if not bestand:
            return

        try:
            onboarding.save_dmz_config(bestand, dmz_config)
        except (OSError, ValueError) as e:
            messagebox.showerror("opslaan mislukt", str(e))
            return

        dmz_opgeslagen = True
        dmz_status.configure(text="config.nieuw.json opgeslagen")
        messagebox.showinfo("opgeslagen", "config.nieuw.json staat klaar.\nKopieer hem naar de DMZ en draai daar:\npython3 config_import.py /home/espress0/config.nieuw.json\nsudo systemctl restart mqtt-bridge")


    def dmz_reset():
        global dmz_bezig, dmz_hub, dmz_config, dmz_opgeslagen

        dmz_bezig = False
        dmz_hub = None
        dmz_config = None
        dmz_opgeslagen = False
        dmz_knop.configure(state="normal")
        dmz_provision_knop.pack_forget()
        dmz_save_knop.configure(state="disabled")
        dmz_status.configure(text="Sensoren: pir (bool) en ldr (raw). MQTT-gegevens blijven op de DMZ (config_import.py neemt ze over).")


    def dmz_terug():
        if dmz_bezig:
            messagebox.showwarning("bezig", "wacht tot de onboarding klaar is")
            return

        if dmz_hub and not dmz_opgeslagen:
            if not messagebox.askyesno("hubtoken", token_kwijt):
                return

        if dmz_hub:
            dmz_reset() # volgende hub kan weer vanaf nul

        toon_start()


    def sluit_app():
        if dmz_bezig or pico_bezig:
            messagebox.showwarning("bezig", "wacht tot de onboarding klaar is")
            return

        if dmz_hub and not dmz_opgeslagen:
            if not messagebox.askyesno("hubtoken", token_kwijt):
                return

        root.destroy()


    def sluit_reden():
        # de hoofdapp mag niet stilletjes dichtgaan als het hubtoken nog niet is opgeslagen
        if dmz_bezig or pico_bezig:
            return "wacht tot de onboarding klaar is"
        if dmz_hub and not dmz_opgeslagen:
            return "sla eerst config.json op, anders ben je het hubtoken kwijt"
        return ""


    def voeg_pico_log(tekst):
        pico_log.configure(state="normal")
        pico_log.insert("end", tekst + "\n")
        pico_log.see("end")
        pico_log.configure(state="disabled")


    def start_pico():
        global pico_bezig

        if pico_bezig:
            return

        naam = pico_naam.get().strip()
        ssid = wifi_ssid.get()
        wachtwoord = wifi_wachtwoord.get()

        if not naam or not ssid.strip() or not wachtwoord:
            messagebox.showwarning("mis", "vul de pico naam, ssid en het wachtwoord in")
            return

        pico_bezig = True
        pico_knop.configure(state="disabled")
        pico_status.configure(text="bezig met bluetooth...")
        voeg_pico_log("[GUI] start onboarding")

        thread = threading.Thread(target=pico_onboarden, args=(naam, ssid, wachtwoord), daemon=True)
        thread.start()


    def pico_onboarden(naam, ssid, wachtwoord):
        try:
            ip = onboarding.onboard_pico(naam, ssid, wachtwoord, log=lambda tekst: pico_berichten.put(("log", tekst)))
            pico_berichten.put(("klaar", ip))
        except Exception as e:
            pico_berichten.put(("fout", str(e)))


    def pico_verwerk():
        global pico_bezig

        if not root.winfo_exists():
            return

        while True:
            try:
                soort, data = pico_berichten.get_nowait()
            except queue.Empty:
                break

            if soort == "log":
                voeg_pico_log(data)
            elif soort == "klaar":
                pico_bezig = False
                pico_knop.configure(state="normal")
                pico_status.configure(text="gelukt, pico ip " + data)
                wifi_wachtwoord.set("") # wachtwoord uit het venster
                messagebox.showinfo("klaar", "pico zit op wifi, ip " + data)
            elif soort == "fout":
                pico_bezig = False
                pico_knop.configure(state="normal")
                pico_status.configure(text="mislukt")
                messagebox.showerror("mislukt", data)

        root.after(100, pico_verwerk)


    def pico_terug():
        if pico_bezig:
            messagebox.showwarning("bezig", "wacht tot de onboarding klaar is")
            return

        toon_start()

    #gui
    # Login scherm
    login_box = ttk.Frame(login_frame)
    login_box.pack(expand=True)

    ttk.Label(login_box, text="AEGIS Onboarding", font=("Verdana", 18)).pack(pady=(0, 6))
    ttk.Label(login_box, text="Log in met je MITM-account om hubs te registreren.").pack(pady=(0, 14))

    login_form = ttk.Frame(login_box)
    login_form.pack()

    ttk.Label(login_form, text="Gebruikersnaam").grid(row=0, column=0, sticky="w", pady=2)
    ttk.Entry(login_form, textvariable=mitm_gebruiker, width=32).grid(row=0, column=1, pady=2)

    ttk.Label(login_form, text="Wachtwoord").grid(row=1, column=0, sticky="w", pady=2)
    ttk.Entry(login_form, textvariable=mitm_wachtwoord, width=32, show="*").grid(row=1, column=1, pady=2)

    login_fout = ttk.Label(login_box, text="", wraplength=420)
    login_fout.pack(pady=(8, 0))

    login_knop = ttk.Button(login_box, text="Inloggen", command=inloggen, style="Accent.TButton")
    login_knop.pack(fill="x", padx=100, pady=(8, 0))

    # Startscherm
    ttk.Label(start_frame, text="AEGIS Onboarding", font=("Verdana", 18)).pack(pady=(20, 4))

    start_login_label = ttk.Label(start_frame, text="")
    start_login_label.pack(pady=(0, 20))

    knoppen = ttk.Frame(start_frame)
    knoppen.pack()

    # DMZ HUB button
    tk.Button(knoppen, text="DMZ HUB", image=dmz_photo, compound=tk.TOP, bg="#7C9DFF", fg="#0B1020", activebackground="#F2F4F8", activeforeground="#0B1020", relief=tk.FLAT, font=("Verdana", 10, "bold"), padx=15, pady=15, command=toon_dmz).grid(row=0, column=0, padx=20)

    # PICO SENSOR button
    tk.Button(knoppen, text="PICO SENSOR", image=pico_photo, compound=tk.TOP, bg="#7C9DFF", fg="#0B1020", activebackground="#F2F4F8", activeforeground="#0B1020", relief=tk.FLAT, font=("Verdana", 10, "bold"), padx=15, pady=15, command=toon_pico).grid(row=0, column=1, padx=20)

    # DMZ scherm
    ttk.Label(dmz_frame, text="DMZ HUB", font=("Verdana", 18)).pack(pady=(0, 2))

    dmz_login_label = ttk.Label(dmz_frame, text="")
    dmz_login_label.pack(pady=(0, 8))

    dmz_form = ttk.Frame(dmz_frame)
    dmz_form.pack()

    ttk.Label(dmz_form, text="Apparaat naam").grid(row=0, column=0, sticky="w", pady=1)
    ttk.Entry(dmz_form, textvariable=apparaat_naam, width=32).grid(row=0, column=1, pady=1)

    dmz_status = ttk.Label(dmz_frame, text="Sensoren: pir (bool) en ldr (raw). MQTT-gegevens blijven op de DMZ (config_import.py neemt ze over).", wraplength=580, justify="left")
    dmz_status.pack(pady=(8, 0))

    dmz_knop = ttk.Button(dmz_frame, text="Registreer hub", command=start_dmz, style="Accent.TButton")
    dmz_knop.pack(fill="x", padx=100, pady=(8, 3))

    dmz_provision_knop = ttk.Button(dmz_frame, text="Pico opnieuw provisionen", command=provision_opnieuw, state="disabled") # alleen zichtbaar als t mislukt

    dmz_bottom = ttk.Frame(dmz_frame)
    dmz_bottom.pack(fill="x", padx=100, pady=(3, 0))

    dmz_save_knop = ttk.Button(dmz_bottom, text="Opslaan config.json", command=dmz_opslaan, state="disabled")
    dmz_save_knop.pack(side="left", fill="x", expand=True, padx=(0, 4))

    ttk.Button(dmz_bottom, text="Terug", command=dmz_terug).pack(side="left")

    # Pico scherm
    ttk.Label(pico_frame, text="PICO SENSOR", font=("Verdana", 18)).pack(pady=(0, 4))
    ttk.Label(pico_frame, text="Zet de pico in setup mode, hij adverteert als PICO_setup_ble.\nHij moet al bij een hub horen (DMZ HUB scherm), hier krijg je alleen wifi.", wraplength=580, justify="center").pack(pady=(0, 6))

    pico_form = ttk.Frame(pico_frame)
    pico_form.pack()

    ttk.Label(pico_form, text="Pico naam").grid(row=0, column=0, sticky="w", pady=2)
    ttk.Entry(pico_form, textvariable=pico_naam, width=32).grid(row=0, column=1, pady=2)

    ttk.Label(pico_form, text="SSID").grid(row=1, column=0, sticky="w", pady=2)
    ttk.Entry(pico_form, textvariable=wifi_ssid, width=32).grid(row=1, column=1, pady=2)

    ttk.Label(pico_form, text="Wachtwoord").grid(row=2, column=0, sticky="w", pady=2)
    ttk.Entry(pico_form, textvariable=wifi_wachtwoord, width=32, show="*").grid(row=2, column=1, pady=2)

    pico_knop = ttk.Button(pico_frame, text="Onboard via bluetooth", command=start_pico, style="Accent.TButton")
    pico_knop.pack(fill="x", padx=100, pady=(8, 4))

    pico_log_frame = ttk.Frame(pico_frame)
    pico_log_frame.pack(fill="both", expand=True, padx=60, pady=(2, 2))

    pico_log = tk.Text(pico_log_frame, height=6, wrap="word", state="disabled")
    pico_log.pack(side="left", fill="both", expand=True)

    pico_scroll = ttk.Scrollbar(pico_log_frame, command=pico_log.yview)
    pico_scroll.pack(side="right", fill="y")
    pico_log.configure(yscrollcommand=pico_scroll.set)

    pico_status = ttk.Label(pico_frame, text="")
    pico_status.pack()

    ttk.Button(pico_frame, text="Terug", command=pico_terug).pack(pady=(4, 0))

    if parent is None:
        toon_login()
    else:
        ingelogd_als.set(gebruikersnaam)
        start_login_label.configure(text="Ingelogd als " + gebruikersnaam)
        toon_start()

    root.protocol("WM_DELETE_WINDOW", sluit_app)
    root.sluit_reden = sluit_reden
    root.after(100, dmz_verwerk)
    root.after(100, pico_verwerk)

    if parent is None:
        root.mainloop()
    else:
        return root


if __name__ == "__main__":
    open_onboarding()
