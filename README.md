# CD-skuffen (Unraid-app)

Gamle danske cd-rom-spil (Pixeline, Magnus og Myggen, Mulle Meck og mange flere) i browseren på iPad og pc.
Spillene kører med de originale Windows-programmer under Wine, og billede og lyd streames med Selkies.

Imaget indeholder **ingen spilfiler**. Du lægger dine egne ISO-filer i en mappe på Unraid, og containeren pakker
dem ud. Originalerne bliver aldrig ændret. De fleste spil kræver ingen rettelser. Spil med særlige behov står i
`SPECIAL` i `discs.py`, og spil der endnu ikke virker, står i `HIDDEN` (se [TODO.md](TODO.md)).

- Image: `ghcr.io/kimmathiesen/pixeline-web-wine:latest`. GitHub Actions bygger det ved hvert push til `main`
  (`.github/workflows/build.yml`). Repoet og imaget har beholdt deres gamle navne.
- Indtil 23-12-2026 lå her også en udgave, der afspillede Pixeline-spillene direkte i browseren med DirPlayer.
  Den er fjernet, men findes i historikken til og med commit `12a6fa7`.

## Opret appen på Unraid

1. Åbn Unraid-terminalen (ikonet `>_` øverst til højre) og hent templaten:

   ```bash
   wget -O /boot/config/plugins/dockerMan/templates-user/my-cdskuffen.xml https://raw.githubusercontent.com/kimmathiesen/pixeline-web/main/unraid/cdskuffen.xml
   ```

2. Opret mappen til ISO-filerne, og kopiér dem derind:

   ```bash
   mkdir -p /mnt/user/data/cdskuffen/iso
   ```

3. Gå til **Docker → Add Container**, og vælg **cdskuffen** i rullemenuen *Template* (under *User templates*).
4. Tjek felterne, og tryk **Apply**.

**Opdatering:** når GitHub Actions har bygget færdigt, viser Docker-fanen "update ready" ved næste tjek. Tryk
**Update**. Du kan også trykke **Check for Updates**.

## Brug

- **iPad og iPhone (én gang pr. enhed):** sæt feltet "Serverens IP" (`HOST_IP`) til Towers adresse. Ellers
  viser Safari kun "WebSocket disconnected". Gør derefter dette på enheden:
  1. Åbn `https://192.168.68.58:3091/cd-skuffen.crt` i Safari, og hent profilen.
  2. **Indstillinger → Generelt → VPN og enhedsadministration:** installer CD-skuffen.
  3. **Indstillinger → Generelt → Om → Indstillinger for godkendte certifikater:** slå CD-skuffen til.

  Certifikatet gælder kun den adresse og holder godt to år. Bagefter laver containeren et nyt ved en
  genstart, og så skal trinnene gentages.
- **Spil:** åbn `https://192.168.68.58:3091` og godkend certifikatet én gang. Lyden kræver https. Skrives adressen uden `https://`,
  sender containeren selv videre til den rigtige.
  Første start pakker alle ISO'er ud til `/mnt/user/data/cdskuffen/spil`, hvilket tager et par minutter.
- **Mapper:** ISO-filerne ligger i `/mnt/user/data/cdskuffen/iso` og de udpakkede spil i `/mnt/user/data/cdskuffen/spil`.
  Wine, installerede og gemte spil, billeder og certifikat ligger i `/mnt/user/appdata/pixeline-wine`. Enkelte spil
  gemmer dog i deres egen mappe under `spil`, så tag backup af begge. Appdata-mappen og imaget
  (`pixeline-web-wine`) har beholdt deres gamle navne.
- **Hvert spil har sit eget Wine-miljø** i `/mnt/user/appdata/pixeline-wine/wine/<spil>`. Skal et spil begynde helt
  forfra, så slet dets mappe dér, mens det ikke kører (spil, der gemmer under `spil`, beholder det gemte).
- **Fra før 23-12-2026:** dengang delte alle spil ét miljø, `/mnt/user/appdata/pixeline-wine/.wine`. Første gang et spil
  startes, får det selv sine filer og gemte spil med derfra. Den gamle mappe bliver kun læst. Den kan slettes, når alle
  de spil, man har gemt noget i, har været startet én gang.
- **Som app på iPad:** åbn siden i Safari, tryk på dele-knappen, og vælg **Føj til hjemmeskærm**. Så får den eget
  ikon og åbner i fuld skærm. Hold iPad'en på langs. Spil i 640×480 og 800×600 forstørres, så de fylder hele skærmen. Kræver et spil 1024×768,
  opdager CD-skuffen det første gang og starter det igen i den størrelse.
- **Nye spil:** læg diskens fil i ISO-mappen, og genstart containeren. `.iso`, `.bin`, `.img` og `.mdf` kan bruges,
  og filnavnet bliver titlen. Skriv helst `Serie - Titel.iso`, for hver serie får sin egen mappe i menuen. Skal spillet installeres, sker det af sig selv ved første tryk (InstallShield, Inno Setup og
  Windows Installer). Vent bare; det tager fra et halvt til et par minutter.
- **Kopibeskyttede diske** (SafeDisc, CD-Cops, StarForce, SecuROM) kan ikke starte fra en fil og bliver derfor udeladt af
  menuen. Mangler et spil, er det som regel derfor.
- **Tilbage til menuen:** brug helst spillets egen "Slut"-knap, for nogle spil gemmer kun der. Ellers tryk på knappen
  ☰ øverst til højre og **Menu**. Trykker du på Menu, mens et spil installeres, begynder installationen forfra næste gang.
- **Pause:** **Menu** spørger, om spillet skal på pause eller lukkes. På pause står det helt stille og bruger ingen
  processorkraft, og knappen **Fortsæt** nederst i menuen går tilbage til præcis samme sted. Der kan være ét spil på pause
  ad gangen: startes et andet, lukkes det første. Låses iPad'en, eller lukkes siden, holder spillet selv pause efter 15
  sekunder (`PAUSE_SECONDS`) og går i gang igen, når siden åbnes. Efter tre dage uden besøg lukkes det (`LEAVE_SECONDS`).
  En pause overlever ikke, at containeren eller serveren genstarter. Brug derfor stadig spillets egen gem-funktion.
- **Spillere:** knappen til højre i proceslinjen (**Alle**) skifter spiller og opretter nye. Hver spiller har sine egne
  gemte spil, favoritter og senest spillede. Under **Alle** ligger det, der var gemt i forvejen. Skal den
  hedde noget andet end Alle, så skriv `"standard": "Navn"` i `appdata/pixeline-wine/spillere.json`. Navnene er ikke
  beskyttet med kode. Fjernes en spiller, bliver kopierne af de gemte spil liggende i `appdata/pixeline-wine/saves/.slettet`.
- **Gå tilbage til et tidligere gemt spil:** CD-skuffen tager en kopi af det, et spil har gemt, når det startes, sættes på
  pause og lukkes. De seneste 20 kopier pr. spil og spiller gemmes. De findes under spiller-knappen → **Gemte spil …**.
  Kopien rummer det, spillet selv har gemt, ikke et øjebliksbillede midt i en bane.
- **Favoritter:** tryk på stjernen på et spils billede. **Senest spillet** og **Favoritter** ligger øverst i menuen.
- **Billeder i menuen:** ligger i `/mnt/user/appdata/pixeline-wine/covers` som `<spil>.png` eller `.jpg`, hvor
  navnet er det samme som spillets mappe under `spil`. Et spil uden billede får selv et skærmbillede,
  første gang det spilles. Billederne er spillenes egen grafik og følger derfor ikke med imaget.
- **Tastatur:** på touchskærme åbner ☰ og **Tastatur** skærmtastaturet. **Piletaster** viser pile og mellemrum på
  skærmen til de spil, der styres sådan, fx båden i Den store legedag. Tryk igen for at skjule dem.
- **Skumlesens hævn** skal installeres første gang, du trykker på den. Klik igennem installationen
  og fjern fluebenet ved DirectX 6.1. Når installationen er færdig, starter spillet af sig selv.
- **Byg bil med Mulle Meck:** tryk OK til beskeden om 256 farver. Skriv et navn og tryk Retur.
  Næste gang trykker du to gange hurtigt på navnet på listen. Hold fingeren på landkortet for at køre.
  Spillet gemmer kun, når man slutter det med værktøjskassen og STOP-skiltet. Derfor kører det videre,
  hvis siden lukkes, men en genstart af containeren mister det, der ikke er gemt.
- **Byg båd med Mulle Meck:** skriv et navn og tryk Retur. Afslut med værktøjskassen og "Afslut spillet",
  ellers gemmes båden ikke.
- **Opdag rummet med Mik Mekanik:** kræver, at ISO'en til Pixeline - I det Vilde Westen også ligger i mappen,
  for spillet låner dens afspiller. Skriv et navn og tryk START. Afslut med værktøjskassen og STOP, ellers
  bliver intet gemt.
- **Byg fly med Mulle Meck:** kræver filen `MULLEMEC.EXE` fra den tyske udgave (Flugzeuge bauen mit Willy
  Werkel) i ISO-mappen. Den danske er kopibeskyttet og kan ikke starte her, men den tyske kan afspille den
  danske disk, på dansk. Skriv et navn og tryk Retur. Afslut med værktøjskassen og STOP. Tryk på skiltets
  øverste halvdel, for spillet reagerer ikke midt på bogstaverne.
- **Ekstradele til Mulle Meck:** læg `.cst`-filerne i `.wine/drive_c/Levende/Mulle/Plugins` (biler) eller
  `Levende/Mullebad/Plugins` (både) i datamappen. Spillet henter dem og tømmer mappen ved næste start.
- **På bedstemors loft:** i introen skal man pumpe Pixeline op på loftet. Tryk hurtigt på håndtaget foran
  dørmanden, omkring 17 gange i træk. Holder man pause i over et sekund, synker hun ned igen.

## Indhold

| Fil | Hvad |
|---|---|
| `wine/` | Dockerfile og spilmenuen (se tabellen nedenfor) |
| `unraid/` | Unraid-template og ikon |
| `.github/workflows/build.yml` | Bygger og publicerer imaget til ghcr.io |
| `.gitea/workflows/build.yml` | Samme til en Gitea med Actions-runner (bruges ikke lige nu) |

I `wine/root/opt/pixeline/`:

| Fil | Hvad |
|---|---|
| `web/menu.js`, `menu.css` | Menuen: en webside oven på streamen, lavet som et skrivebord fra 1998 |
| `web/app.js` | Knapperne under spillet: Menu, tastatur og piletaster |
| `front.py` | Svarer på porten (http og https) og sender `/cd/` til menuen og resten til Selkies |
| `launcher.py` | Giver siden listen over spil og spillere, og tager imod dens knapper |
| `player.py` | Installerer og kører ét spil ad gangen. Tilstanden (menu, installerer, starter, spiller, pause) står kun her |
| `prefixes.py` | Et Wine-miljø pr. spil og spiller, pause, og overflytning fra det gamle fælles miljø |
| `players.py`, `saves.py` | Spillere, favoritter og senest spillede; kopier af gemte spil |
| `discs.py`, `installers.py` | Pakker diske ud, finder spillet på dem, og særregler for enkelte spil |
| `screen.py`, `pointer.py`, `covers.py` | Forstørrelse, musemarkør og billeder til menuen |
