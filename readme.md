# Smart Security met Azure light theme

> 1 op 5 dat midas dit met AI heeft geschreven

Een vereenvoudigde versie van de Smart Security Tkinter-app met het Azure light-thema. De code gebruikt gewone functies en variabelen, zonder classes. Het oorspronkelijke README-bestand staat in `ORIGINAL-README.md`.

## Starten

1. Pak het hele archief uit. Houd `main.py`, `azure.tcl`, de map `theme`, `assets` en `drivers` bij elkaar.
2. Installeer Python 3 met Tkinter. Op sommige Linux-systemen heb je ook `python3-tk` nodig.
3. Open een terminal in de uitgepakte map en voer uit:

   ```bash
   python main.py
   ```

   Gebruik zo nodig `python3 main.py`. Een grafische desktopomgeving is vereist. Installeer eerst de pakketten met `pip install -r requirements.txt`.

## Windows exe

Een kant-en-klare `AEGIS-Desktop.exe` staat bij de releases op GitHub. Zelf bouwen kan met PyInstaller:

```bash
pyinstaller --onefile --windowed --name AEGIS-Desktop --icon aegis.ico --add-data "azure.tcl;." --add-data "aegis.ico;." --add-data "theme;theme" --add-data "assets;assets" --collect-all nus_client --collect-all simplepyble main.py
```

Het logboek (`logboek.json`) komt naast de exe te staan, zodat het blijft bewaard als je de exe opnieuw start.

## Gebruik

Log in met een account dat op de MITM-server bestaat. De app gebruikt standaard `https://mitm-server.5bus.workers.dev`; zet de omgevingsvariabele `MITM_BASE_URL` om een andere server te gebruiken. Activeer het systeem om een opening van de deur, achterdeur of het achterraam te simuleren. Een gesimuleerde opening blijft open, zoals in het oorspronkelijke prototype.

**Let op:** dit is een prototype. De login en het ophalen van gegevens lopen via de MITM-server, maar de deur-, raam- en alarmknoppen zijn nog simulaties zonder verbinding met echte hardware.

## Onboarding

Klik op **Onboarding** (of `python onboardingTK.py`, dan log je daar zelf in). Kies **DMZ hub** of **Pico sensor**, meer hoef je niet te lezen.

- **Hub:** klik op **DMZ hub**, controleer de namen van de hub en de Pico (standaard `DMZ hub` en `AEGIS Pico`) en klik **Start**. De rest gaat vanzelf. De app maakt de hub aan, zoekt de DMZ op je netwerk en stuurt de config. Niet gevonden? Dan probeert hij zelf bluetooth. Mislukt er iets, dan klik je **Opnieuw proberen** (de hub wordt dan niet nog een keer aangemaakt). De hub-naam is lokaal; de server kent alleen de gateway-id.
- **Pico:** je huidige wifi staat al ingevuld, typ alleen het wachtwoord en klik **Verbinden**. De Pico kan alleen 2,4 GHz. De Pico-naam stel je in bij de hub; deze flow stuurt alleen de wifi-gegevens.

De DMZ moet `nus-server[linux]` hebben draaien (zie `../DMZ/README.md`); de app gebruikt `nus-client-plus` voor bluetooth.

## Herkomst en licentie

- Applicatie: https://github.com/five-bit-unit-slop/TKinter-application, commit `7aef6563430e6690ad3c4ef35653ad74595fc224`.
- Azure ttk theme: https://github.com/rdbende/Azure-ttk-theme, commit `997dbbef09563c3a0b2541ae3de5cd774f1640fb`. Het thema is MIT-gelicentieerd; zie `AZURE-LICENSE.txt`. Beide themamappen zijn meegeleverd omdat `azure.tcl` zowel light als dark inlaadt, maar de applicatie selecteert light.
