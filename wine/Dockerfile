# CD-skuffen: old Danish CD-ROM games under Wine, streamed to a browser with Selkies.
# The games run with the original Director projectors; each one gets its own 16-bit Xephyr
# screen (Lillebror refuses 24-bit) inside the 800x600 Selkies display. Mesa's software OpenGL
# is there for DirectDraw games such as Skumlesens hævn: without it Wine draws them black.
FROM debian:trixie AS framecap
RUN apt-get update && apt-get install -y --no-install-recommends gcc-multilib libc6-dev
COPY framecap.c /
RUN gcc -m32 -shared -fPIC -O2 -Wall -Werror -o /framecap.so /framecap.c -ldl

FROM ghcr.io/linuxserver/baseimage-selkies:debiantrixie

RUN dpkg --add-architecture i386 \
 && apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      wine wine32:i386 wine64 xserver-xephyr p7zip-full unshield python3-tk python3-pil python3-pil.imagetk \
      fonts-liberation fonts-comfortaa \
      libgl1 libgl1-mesa-dri libgl1:i386 libgl1-mesa-dri:i386 \
 && rm -rf /var/lib/apt/lists/*

COPY root/ /
COPY --from=framecap /framecap.so /opt/pixeline/
RUN chmod +x /defaults/autostart /opt/pixeline/on-disconnect /custom-cont-init.d/50-certificate \
 && mv /opt/pixeline/keyboard.js /usr/share/selkies/web/ \
 && sed -i 's#</body>#<script src="keyboard.js"></script></body>#' /usr/share/selkies/web/index.html \
 && grep -q keyboard.js /usr/share/selkies/web/index.html

# Kiosk: a fixed 800x600 screen with no Selkies controls, terminal or window menus. Closing
# the page ends most games, so the next visit starts at the game picker (see on-disconnect).
ENV TITLE=CD-skuffen \
    SELKIES_MANUAL_WIDTH=800 \
    SELKIES_MANUAL_HEIGHT=600 \
    SELKIES_MANUAL_RESOLUTION=true \
    SELKIES_ENABLE_RESIZE=false \
    SELKIES_WEB_ROOT=/usr/share/selkies/web \
    SELKIES_UI_SHOW_SIDEBAR="false|locked" \
    SELKIES_ENABLE_CLIPBOARD="false|locked" \
    SELKIES_FILE_TRANSFERS=none \
    SELKIES_RUN_AFTER_DISCONNECT=/opt/pixeline/on-disconnect \
    HARDEN_DESKTOP=true \
    HARDEN_OPENBOX=true \
    NO_DECOR=true \
    RESTART_APP=true

EXPOSE 3001
VOLUME /config
