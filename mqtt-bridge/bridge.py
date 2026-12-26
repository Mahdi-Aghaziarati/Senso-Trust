"""Authenticated MQTT ingress; existing telemetry API remains authoritative."""
import json
import os
import time
import urllib.error
import urllib.request

import paho.mqtt.client as mqtt

TOPIC = 'sensotrust/v1/+/telemetry'
HOST = os.environ['MQTT_HOST']
PASSWORD = os.environ['MQTT_BRIDGE_PASSWORD']
API = os.environ['API_URL']


def connected(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe(TOPIC, qos=1)
        print('MQTT bridge ready', flush=True)
    else:
        print('MQTT broker connection rejected', flush=True)


def received(client, userdata, message):
    try:
        parts = message.topic.split('/')
        if len(parts) != 4 or parts[:2] != ['sensotrust', 'v1'] or parts[3] != 'telemetry':
            return
        if len(message.payload) > 4096:
            return
        obj = json.loads(message.payload)
        if not isinstance(obj, dict) or obj.get('device_id') != parts[2]:
            return
        key = obj.pop('api_key', None)
        if not isinstance(key, str) or not key:
            return
        payload = json.dumps(obj, separators=(',', ':'), allow_nan=False).encode()
        request = urllib.request.Request(API, data=payload, method='POST', headers={
            'Content-Type': 'application/json', 'X-Device-Key': key,
            'Host': '37.152.180.195',
        })
        with urllib.request.urlopen(request, timeout=8) as response:
            response.read(1)
    except urllib.error.HTTPError as exc:
        print(f'MQTT telemetry rejected: HTTP {exc.code}', flush=True)
    except Exception as exc:
        print(f'MQTT telemetry error: {type(exc).__name__}', flush=True)


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='realityproof-bridge', protocol=mqtt.MQTTv311)
client.username_pw_set('bridge', PASSWORD)
client.on_connect = connected
client.on_message = received
while True:
    try:
        client.connect(HOST, 1883, keepalive=30)
        client.loop_forever(retry_first_connection=True)
    except Exception as exc:
        print(f'MQTT bridge reconnecting: {type(exc).__name__}', flush=True)
        time.sleep(3)
