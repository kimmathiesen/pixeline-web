# To do

## CD-skuffen (container cdskuffen, before 2026-12-22 pixeline-wine)

- [x] Pause, copies of saved games, a player for each child, last played and favourites, 2026-12-23. Tested in a container and in a desktop browser (tablet and phone size): 0 % CPU on pause, going on, going back to every copy, separate saves. Not on a real iPad.
- [x] Files a game had saved in its disc's folder before it got a prefix of its own were lost when a named player was the first to start it, 2026-12-24. Now they are copied first. Tested with Silke - Hønsefødder and its real files.
- [x] All 53 games started from the new menu and left again, 2026-12-23: 52 showed a picture; Skumlesens hævn opened its installer as intended.
- [ ] A name typed with the on-screen keyboard of a real iPad: Enter in the menu was swallowed by Selkies, fixed 2026-12-23 and tested with a desktop keyboard only.
- [ ] **RollerCoaster Tycoon** (European original, 1.08.183): installs by itself and shows its title park, but every park closes at once. The program looks at the short name of a folder on the disc, takes our unpacked disc for a copy and quits (hidden check, not in `installers.protection()`). Not worked around. The DRM-free Deluxe edition from GOG has not been tried.
- [ ] **Age of Empires II** (original 1999/2001 disc): SafeDisc, its program is encrypted (`EMPIRES2.ICD`), so it is left out. Microsoft's own trial has no protection: installed by hand in a container 2026-12-24 and started as far as its licence window; not played. From the menu its install fails, because our Enter presses Cancel in its File Copy window.
- [x] The menu is a desktop from 1998, 2026-12-23: a folder for each series, one window, search in the taskbar.
- [x] Hold da helt ferie went black after its intro in 7 of 10 starts on a busy server: winsize.exe was started on Wine's desktop just as the game changed its window. Now winsize.exe starts the game, so there is only one start; 0 of 10 since.
- [x] Web menu and one Wine prefix per game, 2026-12-23. Tested in containers and in a desktop browser: the menu with all 53 games, search, phone size, playing Hulen i træet, Menu during a game and during an install, leaving and coming back; the installs of De alfabetiske lege, Den store legedag (on Unraid's shfs), Mulle Meck's boat and plane, Rummet; the restart on a larger screen (Hønsefødder); and De alfabetiske lege, Byg bil and Kong Gulerod with their files from the old shared prefix.
- [ ] Not tested with the web menu: a real iPad or iPhone (sound after a tap on a card, touch scrolling, the keyboard), the end of Skumlesens hævn's install, and the first scenes of the other games.
- [x] Code review 2026-12-23: Menu during an install started the half-installed game; one unreadable file kept the menu away; Menu before the game had appeared gave two minutes of black; an error at a game's start locked the menu; a full disk left a .tmp file; two games with the same short title broke their series; a program name with a capital Æ, Ø or Å was not recognised. Tested with stand-ins for the games, and the Menu button also with De alfabetiske lege under Wine (during its install, while it played, and right after a tap).

- [x] iOS: "WebSocket disconnected" in a loop, because Safari refused the self-signed certificate for the stream. Works on an iPhone since 2026-12-22 with a certificate for the address (`custom-cont-init.d/50-certificate`); Mulle Meck was played there.
- [ ] Still to check on iOS: sound, the keyboard button, and that the menu is back after closing the page.
- [x] **På bedstemors loft**: does not hang; the intro is a task. The lever in front of the doorman must be tapped about 17 times with less than a second between taps, or the platform sinks again (Intro3.dxr, read with DirPlayer). Tested 2026-12-22 under Wine: the loft and the dragon game work, with sound.
- [ ] **Huset i eventyrskoven**: showed "Script Error. Continue?" once in the village, after a visit to the kitchen. "Yes" closes it and the game goes on. The same click did not bring it back.
- [ ] **I det Vilde Westen**: works as of 2026-12-22. "Not enough memory available for attempted operation" came from Windows' TEMP folder lying on Unraid's user share; it is now `/tmp/wine` inside the container (`TEMP` in prefixes.py). The start menu came up without the message, 1 of 1 tries with the data on the share. Left: "Slut" had not quit the game after 13 s.
- [ ] **Lillebror**: clicking the "Afslut" door does not quit the game. Closing the page, or `wineserver -k`, still brings back the menu.

### New series, night of 2026-12-23

Started from the menu in test containers, first scenes only, with xdotool; the page itself in a desktop browser that emulates touch. Nothing on a real iPad.

- Work, **Magnus og Myggen**: De alfabetiske lege, Den store legedag, Den store skattejagt, Hold da helt ferie, I Afrika, I Australien, I Sydamerika, Jeg vil læse 1, Midnatsmysteriet, Mysteriet om det talende solur, På skattesjov, Quizkampen, Quizkampen 2, Skumlesens skygge, Talbutikken, and the Superstarter editions of Leg og lær and Mollys musikmaskine.
- Work, others: **Silke** Hønsefødder og gulerødder, Syng leg og lær; **Kaj og Andrea** På bondegården, I højeste gear, Prinsessens efterfølger; **Bamse** Bamses cirkus, Bamses julerejse, Bamses allerskønneste spillerum, Spil og leg; **Rasmus Klump** Fnullers isbod, Som landpost (first start: Danish flag, Nej, second "Klik her"); **Flunkerne** Kaos og Kalypso, På månen, Superskurke; **Pixeline** Stjernestøv, Drager over Pixieland, Skolestart; **Pixeline Skolehjælp** Dansk 1, Det lille bjørnehospital, Gennem ild og vand, Pixelines skolevej (the bear hospital and the skolevej first ask about the screen size: Yes).
- Copy-protected, left out by `installers.protection()`: Mollys musikmaskine (original), Pixeline Hotel Skrottenborg, i Pixieland, Magi i Pixieland, Skolehjælp Matematik 1 and 2, Engelsk 1 and 2, Dansk 2, Money or nothing, Det magiske bibliotek, De frygtelige øgler, Rejsen til kroppens indre, Kongekampen, Dyst med dyr, Danmark på spil, Vejr og vind, Byens bedste bud (SafeDisc); Silke Der bor en bager and Mæh, Flunkerne Pirater (StarForce); Rasmus Klump Holder fødselsdag (CD-Cops). Silke Kan du klokken and Skolehjælp Stavning eller kaos are SecuROM, recognised by a section name in the program.
- [ ] **Pixeline Jungleskatten**: its .msi wants DirectX and the Visual C++ runtime installed first (action `AI_VerifyPrereq`).
- [ ] **Skolehjælp Gør læring til leg**: an Advanced Installer package; run without questions it installs nothing. In `HIDDEN`.
- [ ] **Pixeline Syng og leg**: refuses to run in more than 256 colours; an 8-bit Xephyr screen gives wrong colours and the same message.
- [ ] **Bamse og sørøverskatten**: Setup Factory installer in Swedish that stops at its licence page.
- [ ] **Rasmus Klump 3 spil på én cd**: its program is called Start.exe, which Wine takes for its own. Two of the three games work from their own discs.
- [ ] **Jeg vil læse 2**: damaged rip, the installer's cabinet cannot be read.
- [ ] **Den store skattejagt**: once stopped answering in the salon for minutes; a second run got past it. Opening and closing the bag gave wrong colours until the next room.
- [ ] Ignored taps (Quizkampen, På skattesjov, solur, alfabetiske lege) were seen with a 10 ms click. A tap is now 130 ms and the pointer arrives first; confirmed in Talbutikken, not repeated in the others.

### Test round 2026-12-22

Each game was started from the menu in a test container and clicked through its first scenes with xdotool, not in a browser.

- Work: Syng leg og lær, For fulde sejl, I sommerhuset, Kong Gulerod, Fuld af fis og ballade, Hulen i træet, Huset i eventyrskoven, Lillebror, Skumlesens hævn, Mulle Meck, På bedstemors loft (pump the lever), I det Vilde Westen.
- Back at the menu after the game's own quit: Syng leg og lær, Fuld af fis og ballade. The others were not quit that way.
- `on-disconnect` brings back the menu; Mulle Meck keeps running, as intended.
- Sound was measured in all but Syng leg og lær and I sommerhuset.

## New games (added 2026-12-14)

All four are in /mnt/user/isos/pixeline and extracted to /config/games. The three that do not work yet are in `HIDDEN` in discs.py, so they stay out of the menu.

- [x] **Skumlesens hævn** (Magnus & Myggen 3, own engine `mm3run.exe`): works from the menu as of 2026-12-14.
  - The first tap runs the original InstallShield installer. Wine reports Windows 98 to it, and the player clicks through it (untick DirectX 6.1). After that the game starts by itself.
  - It runs on a 24-bit screen with Mesa OpenGL. Sound works.
  - The source was BIN/CUE (MODE1/2352). It was converted to ISO by keeping bytes 16–2064 of each sector.
- [ ] **Thomas og Tim** (Director 5): "requires at least 3MB of free virtual memory" ([Wine bug 44931](https://bugs.winehq.org/show_bug.cgi?id=44931), the free RAM + page-file sum overflows). It passes with a fake `/proc/meminfo` (1 GB) bind-mounted into the container. After that it demands 640x480 in 256 colours: an 8-bit Xephyr screen gives only a black screen, and 16/24-bit gives the error.
- [ ] **Thomas og Tim 2** (Director, `Basedir\T2.exe`): black screen. The log shows the COM class `{e78f7620-96cb-11cf-a00b-444553540000}` is not registered. That is not the cause: Mulle Meck logs the same line and runs. The installer (`setup.exe`) shows only black too.
- [ ] **Magnus og Myggen – Leg og lær** (Windows 3.1, Director 4.0.4, 16-bit):
  - The CD check passes once D: is a CD-ROM. That needs `HKLM\Software\Wine\Drives "d:"="cdrom"` in the 64-bit registry view (`reg add ... /reg:64`), `dosdevices/d:` pointing to the game folder and `d::` to the ISO, and the game started with D:\ as its working directory.
  - It then goes black: Wine's 16-bit DIB.DRV fails (`CreateDC16 Failed to create HBITMAP over memory`, local heap full).
  - Probably a better fit for ScummVM, which supports Director 4.
- [x] **Byg båd med Mulle Meck** (Director 6): works as of 2026-12-22. The exe must be named `MULLEBAD.EXE` in capitals, because its start script looks its own name up in a list. Saving, restarting and importing extra parts tested; no boat sailed yet.
- [x] **Opdag rummet med Mik Mekanik** (Director 9): works from the menu as of 2026-12-22, see `installers.py`.
  - Only its start program `Mikrum.exe` is wrapped in SafeDisc. The films and casts are plain Director 9 files, so the unprotected projector from Pixeline - I det Vilde Westen plays them. The game is shown only when that disc is there too.
  - Tested in a clean container: install, name, sound, intro, launch pad, driving on the map, STOP, credits, back at the menu, and the saved name after a restart. Not tested: building and launching a rocket, and a real iPad.
  - Progress is written to `Scenes/Data.cst` by STOP in the toolbox, hence `keep=True`.
- [x] **Byg fly med Mulle Meck** (own engine, not Director): works from the menu as of 2026-12-22, see `fly()` in `installers.py`.
  - The Danish `MulleMeck.exe` is encrypted by SafeDisc. The German edition (archive.org, `Flugzeuge_bauen_Willy_Werkel`) is not, and its engine files are identical, so its `MULLEMEC.EXE` plays the Danish data. It lies next to the ISOs, not in this repo; the game is hidden without it.
  - `Data/User` and `Data/Save` must exist, or the game saves nothing and does not say so.
  - It adds up mouse movements and sees a button only when the pointer moves: `pointer.py`. Without it short taps on the barn were ignored; with it 18 of 18 worked.
  - Uncapped it draws 500 pictures a second: `framecap.c` holds it at 60. Wine's gdi renderer made the picture flicker black, so it is not used.
  - The installer reports a CRC error in `sounds.up`, but the file's index is intact and the sound plays.
  - Tested in a container: name, sound, barn, carrying parts out, STOP, back at the menu, and the saved name after a restart. Not tested: assembling and flying a plane, and a real iPad.
  - In the middle of the STOP sign's letters a tap does nothing; the upper half works.
- [x] **Byg bil med Mulle Meck** (Director, 32-bit): works from the menu as of 2026-12-22.
  - Tested: sound, typing a name, fetching parts and building a car that drives, the map, a visit to Skrottenborg, the diploma, quitting back to the menu, and the saved car after a restart.
  - The launcher recreates what the original installer lays out in `C:\Levende\Mulle`. Only `FILEIO.X32` goes in Xtras: with the other Xtras there, closing the diploma gives "XLib file not found".
  - Both `b:` and `d:` point at the extracted disc.
  - Progress lives in `C:\Levende\Mulle\Data\DATA.CST` and is written only by the game's own quit (toolbox, STOP sign). `keep=True` therefore leaves it running when the page is closed.
  - [ ] It says at every start that it works best in 256 colours, and OK must be tapped. An 8-bit screen has not been tried.
  - [ ] Check on the iPad that the keyboard button opens the iOS keyboard. Tested only in a desktop browser emulating touch.
