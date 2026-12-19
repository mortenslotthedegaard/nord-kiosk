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
COPY kiosk.py test-screen.html /opt/nord-kiosk/
COPY policies.json /etc/chromium/policies/managed/nord.json
CMD ["python3", "/opt/nord-kiosk/kiosk.py"]
