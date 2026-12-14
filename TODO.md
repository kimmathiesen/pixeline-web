# To do

## pixeline-wine

- [ ] Test it on the iPad at https://192.168.68.58:3091. Check sound, check touch, and check that the game is back at the menu after closing the page.
- [ ] **I det Vilde Westen**: under Wine it fails with "Not enough memory available for attempted operation" after it loads its .cxt files. These changes did not help: 16/24-bit colour, 640x480/800x600/1024x768, winxp/win98, running without a virtual desktop. The game uses the Xtras ZipXtra, ProgCopy, Multiusr and PMatic. Once Mesa OpenGL and PulseAudio were in place, the error message stopped appearing, but the screen stays black and the process sits idle.
- [ ] **Lillebror**: clicking the "Afslut" door does not quit the game. Closing the page, or `wineserver -k`, still brings back the menu.

## New games (added 2026-12-14)

All four are in /mnt/user/isos/pixeline and extracted to /config/games. The three that do not work yet are in `HIDDEN` in launcher.py, so they stay out of the menu.

- [x] **Skumlesens hævn** (Magnus & Myggen 3, own engine `mm3run.exe`): works from the menu as of 2026-12-14.
  - The first tap runs the original InstallShield installer. Wine reports Windows 98 to it, and the player clicks through it (untick DirectX 6.1). After that the game starts by itself.
  - It runs on a 24-bit screen with Mesa OpenGL. Sound works.
  - The source was BIN/CUE (MODE1/2352). It was converted to ISO by keeping bytes 16–2064 of each sector.
- [ ] **Thomas og Tim** (Director 5): "requires at least 3MB of free virtual memory" ([Wine bug 44931](https://bugs.winehq.org/show_bug.cgi?id=44931), the free RAM + page-file sum overflows). It passes with a fake `/proc/meminfo` (1 GB) bind-mounted into the container. After that it demands 640x480 in 256 colours: an 8-bit Xephyr screen gives only a black screen, and 16/24-bit gives the error.
- [ ] **Thomas og Tim 2** (Director, `Basedir\T2.exe`): black screen. The log shows the COM class `{e78f7620-96cb-11cf-a00b-444553540000}` is not registered. The installer (`setup.exe`) shows only black too.
- [ ] **Magnus og Myggen – Leg og lær** (Windows 3.1, Director 4.0.4, 16-bit):
  - The CD check passes once D: is a CD-ROM. That needs `HKLM\Software\Wine\Drives "d:"="cdrom"` in the 64-bit registry view (`reg add ... /reg:64`), `dosdevices/d:` pointing to the game folder and `d::` to the ISO, and the game started with D:\ as its working directory.
  - It then goes black: Wine's 16-bit DIB.DRV fails (`CreateDC16 Failed to create HBITMAP over memory`, local heap full).
  - Probably a better fit for ScummVM, which supports Director 4.
