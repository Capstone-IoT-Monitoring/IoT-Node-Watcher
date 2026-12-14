class DeviceRegistry:

    def __init__(self):
        self.devices = {}

    def register(self, device):
        device_id = device.device_id
        self.devices[device_id] = device

        print(
            f"[REGISTRY] Registered {device_id} "
            f"({type(device).__name__})",
            flush=True
        )

    def get_device(self, device_id):
        return self.devices.get(device_id)

    def get_all_devices(self):
        return list(self.devices.values())

    def remove_device(self, device_id):
        return self.devices.pop(device_id, None)

    def count(self):
        return len(self.devices)