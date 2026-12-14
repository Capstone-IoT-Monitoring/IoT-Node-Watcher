
class DeviceRegistry:

    def __init__(self):
        # Stores devices using their unique device IDs
        self.devices = {}

    def register_device(self, device):
        """Register a new IoT device."""

        device_id = device.device_id

        if device_id in self.devices:
            print(f"[REGISTRY] Device already registered: {device_id}")
            return False

        self.devices[device_id] = device

        print(
            f"[REGISTRY] Registered device: "
            f"{device.name} ({device_id})"
        )

        return True

    def get_device(self, device_id):
        """Retrieve a device by its ID."""

        return self.devices.get(device_id)

    def get_all_devices(self):
        """Return all registered devices."""

        return list(self.devices.values())

    def remove_device(self, device_id):
        """Remove a device from the registry."""

        if device_id not in self.devices:
            return False

        device = self.devices.pop(device_id)

        print(
            f"[REGISTRY] Removed device: {device.name}"
        )

        return True

    def get_device_count(self):
        """Return the number of registered devices."""

        return len(self.devices)
