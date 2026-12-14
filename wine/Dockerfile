# Pixeline under Wine, streamed to a browser with Selkies.
# The games run with the original Director projectors; each one gets its own 16-bit Xephyr
# screen (Lillebror refuses 24-bit) inside the 800x600 Selkies display. Mesa's software OpenGL
# is there for DirectDraw games such as Skumlesens hævn: without it Wine draws them black.
FROM ghcr.io/linuxserver/baseimage-selkies:debiantrixie

RUN dpkg --add-architecture i386 \
 && apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      wine wine32:i386 wine64 xserver-xephyr p7zip-full python3-tk fonts-liberation \
      libgl1 libgl1-mesa-dri libgl1:i386 libgl1-mesa-dri:i386 \
 && rm -rf /var/lib/apt/lists/*

COPY root/ /
RUN chmod +x /defaults/autostart

# Kiosk: a fixed 800x600 screen with no Selkies controls, terminal or window menus. Closing
# the page ends the game, so the next visit always starts at the game picker.
ENV TITLE=Pixeline \
    SELKIES_MANUAL_WIDTH=800 \
    SELKIES_MANUAL_HEIGHT=600 \
    SELKIES_MANUAL_RESOLUTION=true \
    SELKIES_ENABLE_RESIZE=false \
    SELKIES_UI_SHOW_SIDEBAR="false|locked" \
    SELKIES_ENABLE_CLIPBOARD="false|locked" \
    SELKIES_FILE_TRANSFERS=none \
    SELKIES_RUN_AFTER_DISCONNECT="WINEPREFIX=/config/.wine wineserver -k" \
    HARDEN_DESKTOP=true \
    HARDEN_OPENBOX=true \
    NO_DECOR=true \
    RESTART_APP=true

EXPOSE 3001
VOLUME /config
