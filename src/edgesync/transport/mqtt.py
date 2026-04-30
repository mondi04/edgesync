import anyio
from typing import Any, Optional

import paho.mqtt.client as mqtt


class MqttTransport:
    """Minimal MQTT transport wrapper using paho-mqtt.

    The implementation runs the paho network loop in a background thread
    and uses `anyio.to_thread.run_sync` for blocking operations.
    """

    def __init__(self, broker: str = "localhost", port: int = 1883, client_id: Optional[str] = None):
        self.broker = broker
        self.port = port
        self.client = mqtt.Client(
            client_id=client_id,
            callback_api_version=getattr(mqtt, "CallbackAPIVersion").VERSION2,
        )
        self._connected = anyio.Event()

        def _on_connect(client: Any, userdata: Any, flags: Any, rc: int, properties: Any = None) -> None:
            if rc == 0:
                try:
                    self._connected.set()
                except Exception:
                    pass

        self.client.on_connect = _on_connect

    async def connect(self, timeout: float = 5.0) -> None:
        def _sync_connect() -> None:
            self.client.connect(self.broker, self.port)
            self.client.loop_start()

        await anyio.to_thread.run_sync(_sync_connect)
        with anyio.move_on_after(timeout):
            await self._connected.wait()

    async def disconnect(self) -> None:
        await anyio.to_thread.run_sync(self.client.loop_stop)
        await anyio.to_thread.run_sync(self.client.disconnect)

    async def publish(self, topic: str, payload: str, qos: int = 0, retain: bool = False) -> None:
        await anyio.to_thread.run_sync(self.client.publish, topic, payload, qos, retain)
