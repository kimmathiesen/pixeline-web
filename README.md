# Pixeline i browseren (Unraid-app)

Kører de gamle Pixeline-spil i browseren på iPad og pc. Bag det ligger en rettet udgave af
[DirPlayer](https://github.com/igorlira/dirplayer-rs) (GPL-3), som afspiller Director-filer.

Imaget indeholder **ingen spilfiler**. Du lægger dine egne ISO-filer i en mappe på Unraid, og
containeren gør dem klar første gang, den starter. Originalerne bliver aldrig ændret.

Status: Kun "Syng, leg og lær" er testet og kan spilles med lyd. De andre spil bliver også
klargjort og vist på listen, men de er ikke afprøvet endnu.

- Image: `ghcr.io/kimmathiesen/pixeline-web:latest`. GitHub Actions bygger det ved hvert push
  til `main` (`.github/workflows/build.yml`).
- Template: `https://raw.githubusercontent.com/kimmathiesen/pixeline-web/main/unraid/pixeline.xml`

## Hvis Unraid ikke kan hente imaget

Pakken `pixeline-web` er offentlig, fordi repoet er det. Hvis Unraid alligevel melder
"unauthorized" eller "denied", så gør pakken offentlig manuelt:

1. Gå til https://github.com/users/kimmathiesen/packages/container/package/pixeline-web
2. **Package settings** → **Change visibility** → **Public**.

## Opret appen på Unraid

1. Åbn Unraid-terminalen (ikonet `>_` øverst til højre) og hent templaten:

   ```bash
   wget -O /boot/config/plugins/dockerMan/templates-user/my-pixeline.xml https://raw.githubusercontent.com/kimmathiesen/pixeline-web/main/unraid/pixeline.xml
   ```

2. Opret mappen til ISO-filerne, og kopiér dine Pixeline-ISO'er derind, fx via
   `\\tower\isos\pixeline`:

   ```bash
   mkdir -p /mnt/user/isos/pixeline
   ```

   Filnavnet bliver spillets titel, fx `Pixeline - Syng, leg og lær.iso`.

3. Gå til **Docker → Add Container**, og vælg **pixeline** i rullemenuen *Template* (under
   *User templates*).

4. Tjek felterne, og tryk **Apply**:

   | Felt | Standard |
   |---|---|
   | WebUI | port `8642` |
   | ISO-mappe | `/mnt/user/isos/pixeline` |
   | Spildata | `/mnt/user/appdata/pixeline` |

Appen ligger nu på Docker-fanen med ikon, WebUI-knap og autostart ligesom en app fra
Community Apps. Første start tager et minuts tid pr. spil, mens ISO'erne pakkes ud. Følg med
i containerens log eller på forsiden.

## Opdatering

Når der er pushet til `main`, og GitHub Actions har bygget færdigt, viser Docker-fanen
"update ready" ved næste tjek. Tryk **Update**. Du kan også trykke **Check for Updates**.

## Spil på iPad

1. Åbn `http://192.168.68.58:8642` i Safari.
2. Tryk på dele-knappen og vælg **Føj til hjemmeskærm**. Så åbner spillet i fuld skærm som en app.
3. Vend iPad'en på langs og tryk **Tryk for at starte**. Det tryk er nødvendigt, for ellers
   tillader iOS ikke lyd.

## Nye spil

- **Nyt spil:** læg ISO'en i ISO-mappen og genstart containeren.
- **Gør et spil klar igen:** slet dets mappe under `/mnt/user/appdata/pixeline/` og genstart.

## CD-skuffen (Wine-udgaven, container `cdskuffen`)

En anden container, der kører spillene med de originale Windows-programmer under Wine og
streamer billede og lyd til browseren med Selkies. De fleste spil kræver ingen rettelser. Spil med
særlige behov står i `SPECIAL` i `launcher.py`, og spil der endnu ikke virker, står i `HIDDEN`
(se [TODO.md](TODO.md)).

- **Opret:** som ovenfor, men med template-URL'en
  `https://raw.githubusercontent.com/kimmathiesen/pixeline-web/main/unraid/cdskuffen.xml`.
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
- **Som app på iPad:** åbn siden i Safari, tryk på dele-knappen, og vælg **Føj til hjemmeskærm**. Så får den eget
  ikon og åbner i fuld skærm. Hold iPad'en på langs. Spil i 640×480 og 800×600 forstørres, så de fylder hele skærmen. Kræver et spil 1024×768,
  opdager CD-skuffen det første gang og starter det igen i den størrelse.
- **Nye spil:** læg diskens fil i ISO-mappen, og genstart containeren. `.iso`, `.bin`, `.img` og `.mdf` kan bruges,
  og filnavnet bliver titlen. Skriv helst `Serie - Titel.iso`: når der er flere end 12 spil, viser menuen en flise
  pr. serie. Skal spillet installeres, sker det af sig selv ved første tryk (InstallShield, Inno Setup og
  Windows Installer). Vent bare; det tager fra et halvt til et par minutter.
- **Kopibeskyttede diske** (SafeDisc, CD-Cops, StarForce, SecuROM) kan ikke starte fra en fil og bliver derfor udeladt af
  menuen. Mangler et spil, er det som regel derfor.
- **Tilbage til menuen:** brug helst spillets egen "Slut"-knap, for nogle spil gemmer kun der. Ellers tryk på knappen
  ☰ øverst til højre og **Menu**.
- **Pause:** låses iPad'en, eller lukkes siden, venter spillet i 10 minutter og fortsætter, hvor man slap. Derefter
  lukkes det. Tiden kan ændres med variablen `LEAVE_SECONDS`. Mulle Meck og Mik Mekanik bliver ved med at køre.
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
| `server.py` | Webserver: spilliste, afspillerside og spilfiler (tåler forkerte store/små bogstaver i stierne) |
| `prepare.py` | Klargør en ISO: pakker ud, trækker startfilmen ud af .exe, retter Lingo-navne, små bogstaver |
| `player/` | Den rettede DirPlayer. `dirplayer-pixeline.patch` viser ændringerne i forhold til v0.8.1 |
| `wine/` | CD-skuffen: Dockerfile og spilmenuen (`launcher.py` med flere i `root/opt/pixeline/`) |
| `unraid/` | Unraid-templates og ikon |
| `.github/workflows/build.yml` | Bygger og publicerer imaget til ghcr.io |
| `.gitea/workflows/build.yml` | Samme til en Gitea med Actions-runner (bruges ikke lige nu) |
