FROM debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates chromium chromium-sandbox python3 gosu xserver-xorg-core \
    xserver-xorg-input-libinput x11-xserver-utils x11-utils xinput xauth openbox \
    xkb-data libgl1-mesa-dri libegl-mesa0 mesa-va-drivers intel-media-va-driver \
    fonts-dejavu-core dbus-x11 udev && \
    rm -rf /var/lib/apt/lists/* && \
    useradd --create-home --uid 10001 --shell /usr/sbin/nologin kiosk
COPY kiosk.py /opt/nord-kiosk/kiosk.py
COPY policies.json /etc/chromium/policies/managed/nord.json
CMD ["python3", "/opt/nord-kiosk/kiosk.py"]
