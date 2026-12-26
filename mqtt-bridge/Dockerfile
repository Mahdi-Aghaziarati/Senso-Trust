FROM python:3.11-alpine
RUN pip install --no-cache-dir 'paho-mqtt>=2,<3' && adduser -D -u 10001 bridge
WORKDIR /srv
COPY bridge.py /srv/bridge.py
USER 10001:10001
CMD ["python", "/srv/bridge.py"]
