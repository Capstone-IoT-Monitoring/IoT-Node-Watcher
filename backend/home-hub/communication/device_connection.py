
class DeviceConnection:

    def __init__(
        self,
        device_id: str,
        protocol: str,
        endpoint: str = None,
        broker: str = None,
        port: int = 1883,
        telemetry_topic: str = None,
        command_topic: str = None
    ):
        self.device_id = device_id
        self.protocol = protocol
        self.endpoint = endpoint
        self.broker = broker
        self.port = port
        self.telemetry_topic = telemetry_topic
        self.command_topic = command_topic
