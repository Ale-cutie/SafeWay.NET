import os
import json
from pathlib import Path
import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from .kineis_storage import store_message

load_dotenv(Path(__file__).resolve().parents[1] / '.env')


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe(os.environ['KINEIS_MQTT_TOPIC'])
        print('Connected to Kineis MQTT')
    else:
        print('MQTT connection failed:', reason_code)


def on_message(client, userdata, message):
    try:
        data = json.loads(message.payload.decode('utf-8'))
        if data.get('CRC_OK') not in (True, 1):
            print('Missing or invalid CRC')
            return
        payload = data.get('RAW_DATA')
        if not isinstance(payload, str):
            print('RAW_DATA not found')
            return
        result = store_message(payload, str(data.get('device_id', 'unknown')), 'kineis_mqtt')
        print('Kineis message received:', result)
    except (ValueError, TypeError, AttributeError) as error:
        print('MQTT decoding error:', error)


def start_mqtt():
    host = os.getenv('KINEIS_MQTT_HOST')
    topic = os.getenv('KINEIS_MQTT_TOPIC')
    if not host or not topic:
        print('Kineis MQTT not configured')
        return None
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    username = os.getenv('KINEIS_MQTT_USERNAME')
    if username:
        client.username_pw_set(username, os.getenv('KINEIS_MQTT_PASSWORD'))
    client.tls_set()
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async(host, int(os.getenv('KINEIS_MQTT_PORT', '8883')), 60)
    client.loop_start()
    return client
