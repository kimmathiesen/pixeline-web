# CD-skuffen: old Danish CD-ROM games under Wine, streamed to a browser with Selkies.
# The games run with the original Director projectors; each one gets its own 16-bit Xephyr
# screen (Lillebror refuses 24-bit) inside the 1024x768 Selkies display. Mesa's software OpenGL
# is there for DirectDraw games such as Skumlesens hævn: without it Wine draws them black.
FROM debian:trixie AS framecap
RUN apt-get update && apt-get install -y --no-install-recommends gcc-multilib libc6-dev gcc-mingw-w64-i686
COPY framecap.c winsize.c /
RUN i686-w64-mingw32-gcc -mwindows -O2 -Wall -Werror -s -o /winsize.exe /winsize.c
RUN gcc -m32 -shared -fPIC -O2 -Wall -Werror -o /framecap.so /framecap.c -ldl

FROM ghcr.io/linuxserver/baseimage-selkies:debiantrixie

RUN dpkg --add-architecture i386 \
 && apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      wine wine32:i386 wine64 xserver-xephyr p7zip-full unshield xdotool x11-utils python3-tk python3-pil \
      fonts-liberation \
      libgl1 libgl1-mesa-dri libgl1:i386 libgl1-mesa-dri:i386 \
 && rm -rf /var/lib/apt/lists/*

# ?v=2: Safari keeps an old home screen icon until its address changes; raise it with a new icon
# selkies-core.js: a tap is a click of 10 ms, which Magnus og Myggen's games do not notice; 130 ms works
COPY root/ /
COPY --from=framecap /framecap.so /winsize.exe /opt/pixeline/
RUN chmod +x /defaults/autostart /opt/pixeline/on-* /etc/s6-overlay/s6-rc.d/svc-front/run /custom-cont-init.d/* \
 && cp /opt/pixeline/web/*.js /opt/pixeline/web/*.css /usr/share/selkies/web/ \
 && cd /usr/share/selkies/web \
 && sed -i -e 's#</head>#<link rel="stylesheet" href="menu.css"></head>#' -e 's#</body>#<script src="menu.js"></script><script src="app.js"></script></body>#' -e 's#<html lang="en">#<html lang="da">#' \
      -e 's#<title>Selkies</title>#<title>CD-skuffen</title><meta name="apple-mobile-web-app-title" content="CD-skuffen">#' \
      -e 's#content="black-translucent"#content="black"#' \
      -e 's#\(rel="apple-touch-icon" href="\)[^"]*#\1icon-512.png?v=2#' index.html \
 && grep -q 'menu.css.*app.js' index.html && grep -q 'icon-512.png?v=2' index.html && grep -q '<title>CD-skuffen' index.html \
 && sed -i 's/\(this\.buttonMask&=-2,this\._sendMouseState()},\)10)/\1130)/' selkies-core.js \
 && grep -q '_sendMouseState()},130)' selkies-core.js

# SCALING_DPI: a phone or tablet asks for 2 or 3 times 96, and the window manager then made the menu
# three times too large, so that nothing but its background was on the screen.
# front.py answers on 3001 and shares it between Selkies (3000) and the menu (3002).
# CUSTOM_HTTPS_PORT: Selkies must have one, but it is not used.
# Kiosk: a fixed 1024x768 screen with no Selkies controls, terminal or window menus. Closing
# the page ends most games after a while, so the next visit starts at the menu (see left() in
# player.py).
ENV TITLE=CD-skuffen \
    SELKIES_UI_ICON=/opt/pixeline/web/icon-512.png \
    SELKIES_MANUAL_WIDTH=1024 \
    SELKIES_MANUAL_HEIGHT=768 \
    SELKIES_MANUAL_RESOLUTION=true \
    SELKIES_ENABLE_RESIZE=false \
    SELKIES_SCALING_DPI=96 \
    CUSTOM_HTTPS_PORT=3443 \
    SELKIES_WEB_ROOT=/usr/share/selkies/web \
    SELKIES_UI_SHOW_SIDEBAR="false|locked" \
    SELKIES_ENABLE_CLIPBOARD="false|locked" \
    SELKIES_FILE_TRANSFERS=none \
    SELKIES_RUN_AFTER_CONNECT=/opt/pixeline/on-connect \
    SELKIES_RUN_AFTER_DISCONNECT=/opt/pixeline/on-disconnect \
    HARDEN_DESKTOP=true \
    HARDEN_OPENBOX=true \
    NO_DECOR=true \
    RESTART_APP=true

EXPOSE 3001
VOLUME /config
