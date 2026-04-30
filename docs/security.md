# Security

`edgesync` runs locally, but the transport still needs the same basic protections as any MQTT-based control plane.

## TLS

Use `mqtts://` broker URLs and provide certificate paths when you need encrypted transport.

```python
from edgesync import DeviceConfig, FleetConfig

config = DeviceConfig(
    device_id="pi-boot",
    broker_url="mqtts://broker.example.com:8883",
)
```

When TLS fields are present, the MQTT client is configured with the CA certificate, client certificate, and client private key before connecting.

## Username and password authentication

If your broker requires credentials, set `username` and `password` in the config models. The client applies them before the connection attempt.

Use broker-specific credentials rather than reusing admin accounts across devices.

## Last Will and Testament

Agents publish an MQTT last-will message so the fleet can detect unexpected disconnects.

- Topic: `edgesync/status/<device_id>`
- Payload: `offline`
- QoS: `1`
- Retain: `true`

On a clean connect, the agent publishes `online` to the same topic.

## Signed payloads

For high-trust deployments, sign payloads with a shared HMAC key and verify them on receive.

- The signing key must be distributed out of band.
- Do not send the key through MQTT.
- Reject unsigned or tampered payloads before applying the change.

This prevents devices from accepting forged updates if the broker or a topic subscription is compromised.
