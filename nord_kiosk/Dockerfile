# Build only the modified open-source Weston keyboard; runtime Weston remains Debian-packaged.
FROM debian:trixie-slim AS keyboard-build
ENV DEBIAN_FRONTEND=noninteractive
RUN sed -i 's/^Types: deb$/Types: deb deb-src/' /etc/apt/sources.list.d/debian.sources && \
    apt-get update && apt-get install -y --no-install-recommends patch build-essential meson ninja-build && \
    apt-get build-dep -y --no-install-recommends weston
WORKDIR /build
RUN apt-get source weston=14.0.2-1
COPY keyboard/nord-keyboard.patch /build/nord-keyboard.patch
WORKDIR /build/weston-14.0.2
RUN patch --batch --fuzz=0 -p1 < /build/nord-keyboard.patch && \
    meson setup build -Dbackend-vnc=false -Dbackend-rdp=false -Dscreenshare=false \
    -Dbackend-pipewire=false -Dpipewire=false -Dremoting=false -Dbackend-drm-screencast-vaapi=false \
    -Dtests=false -Ddoc=false -Ddemo-clients=false && \
    meson compile -C build weston-keyboard

FROM debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates chromium chromium-sandbox python3 gosu weston seatd wayland-utils \
    libgl1-mesa-dri libegl-mesa0 mesa-va-drivers intel-media-va-driver \
    fonts-dejavu-core fontconfig fontconfig-config dbus-daemon dbus-x11 xkb-data udev && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd waylandshare && \
    useradd --create-home --uid 10001 --shell /usr/sbin/nologin -U -G waylandshare kiosk && \
    useradd --create-home --uid 10002 --shell /usr/sbin/nologin -U compositor && \
    useradd --create-home --uid 10003 --shell /usr/sbin/nologin -U -G waylandshare keyboardtest
COPY --from=keyboard-build /build/weston-14.0.2/build/clients/weston-keyboard /usr/local/libexec/nord-keyboard
COPY keyboard/LICENSE /usr/local/share/doc/nord-keyboard/LICENSE
COPY kiosk.py test-screen.html /opt/nord-kiosk/
COPY policies.json /etc/chromium/policies/managed/nord.json
CMD ["python3", "/opt/nord-kiosk/kiosk.py"]
