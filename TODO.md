# To do

## CD-skuffen (container cdskuffen, before 2026-12-22 pixeline-wine)

- [x] iOS: "WebSocket disconnected" in a loop, because Safari refused the self-signed certificate for the stream. Works on an iPhone since 2026-12-22 with a certificate for the address (`custom-cont-init.d/50-certificate`); Mulle Meck was played there.
- [ ] Still to check on iOS: sound, the keyboard button, and that the menu is back after closing the page.
- [x] **På bedstemors loft**: does not hang; the intro is a task. The lever in front of the doorman must be tapped about 17 times with less than a second between taps, or the platform sinks again (Intro3.dxr, read with DirPlayer). Tested 2026-12-22 under Wine: the loft and the dragon game work, with sound.
- [ ] **Huset i eventyrskoven**: showed "Script Error. Continue?" once in the village, after a visit to the kitchen. "Yes" closes it and the game goes on. The same click did not bring it back.
- [ ] **I det Vilde Westen**: playable as of 2026-12-22: tap OK in the error below and the game starts (2 of 2 tries; the menu, the office and the sheriff's room work, with sound). Left: get rid of the message, and "Slut" had not quit the game after 13 s. Earlier notes: under Wine it fails with "Not enough memory available for attempted operation" after it loads its .cxt files. These changes did not help: 16/24-bit colour, 640x480/800x600/1024x768, winxp/win98, running without a virtual desktop. The game uses the Xtras ZipXtra, ProgCopy, Multiusr and PMatic. Once Mesa OpenGL and PulseAudio were in place, the error message stopped appearing, but the screen stays black and the process sits idle.
- [ ] **Lillebror**: clicking the "Afslut" door does not quit the game. Closing the page, or `wineserver -k`, still brings back the menu.

### Test round 2026-12-22

Each game was started from the menu in a test container and clicked through its first scenes with xdotool, not in a browser.

- Work: Syng leg og lær, For fulde sejl, I sommerhuset, Kong Gulerod, Fuld af fis og ballade, Hulen i træet, Huset i eventyrskoven, Lillebror, Skumlesens hævn, Mulle Meck, På bedstemors loft (pump the lever), I det Vilde Westen (tap OK first).
- Back at the menu after the game's own quit: Syng leg og lær, Fuld af fis og ballade. The others were not quit that way.
- `on-disconnect` brings back the menu; Mulle Meck keeps running, as intended.
- Sound was measured in all but Syng leg og lær and I sommerhuset.

## New games (added 2026-12-14)

All four are in /mnt/user/isos/pixeline and extracted to /config/games. The three that do not work yet are in `HIDDEN` in launcher.py, so they stay out of the menu.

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
- [x] **Opdag rummet med Mik Mekanik** (Director 9): works from the menu as of 2026-12-22, see `rummet.py`.
  - Only its start program `Mikrum.exe` is wrapped in SafeDisc. The films and casts are plain Director 9 files, so the unprotected projector from Pixeline - I det Vilde Westen plays them. The game is shown only when that disc is there too.
  - Tested in a clean container: install, name, sound, intro, launch pad, driving on the map, STOP, credits, back at the menu, and the saved name after a restart. Not tested: building and launching a rocket, and a real iPad.
  - Progress is written to `Scenes/Data.cst` by STOP in the toolbox, hence `keep=True`.
- [ ] **Byg fly med Mulle Meck** (own engine, not Director): the game code itself, `MulleMeck.exe`, is encrypted by SafeDisc, so another player does not help. The installer also reports a CRC error in `sounds.up`.
  - The German edition (archive.org `Flugzeuge_bauen_Willy_Werkel`) was published without SafeDisc: `SETUP/MULLEMEC.EXE`, 389,120 bytes. Its `data.up` and `map.up` are the same size as the Danish ones; speech is in `sounds.up` and texts in `strings.txt`. Not tried yet: that program with the Danish files.
- [x] **Byg bil med Mulle Meck** (Director, 32-bit): works from the menu as of 2026-12-22.
  - Tested: sound, typing a name, fetching parts and building a car that drives, the map, a visit to Skrottenborg, the diploma, quitting back to the menu, and the saved car after a restart.
  - The launcher recreates what the original installer lays out in `C:\Levende\Mulle`. Only `FILEIO.X32` goes in Xtras: with the other Xtras there, closing the diploma gives "XLib file not found".
  - Both `b:` and `d:` point at the extracted disc.
  - Progress lives in `C:\Levende\Mulle\Data\DATA.CST` and is written only by the game's own quit (toolbox, STOP sign). `keep=True` therefore leaves it running when the page is closed.
  - [ ] It says at every start that it works best in 256 colours, and OK must be tapped. An 8-bit screen has not been tried.
  - [ ] Check on the iPad that the keyboard button opens the iOS keyboard. Tested only in a desktop browser emulating touch.
