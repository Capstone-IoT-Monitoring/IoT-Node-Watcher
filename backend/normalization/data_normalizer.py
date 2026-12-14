
class DataNormalizer:

    @staticmethod
    def normalize_shelly(data, device_id, device_name):
        """Normalize Shelly HTTP telemetry."""

        switch = data.get("switch:0", {})
        temperature = data.get("temperature:0", {})

        return {
            "id": device_id,
            "name": device_name,
            "online": True,
            "values": {
                "temperature_c": temperature.get("tC"),
                "humidity_pct": None
            }
        }

    @staticmethod
    def normalize_sonoff(item_data: dict, device_id: str, device_name: str) -> dict:
        """Normalize Sonoff MQTT telemetry."""

        return {
            "id": device_id,
            "name": device_name,
            "online": True,
            "values": {
                "temperature_c": float(
                    item_data["currentTemperature"]
                ) if item_data.get("currentTemperature") is not None else None,

                "humidity_pct": float(
                    item_data["currentHumidity"]
                ) if item_data.get("currentHumidity") is not None else None
            }
        }

    @staticmethod
    def normalize_govee(data, device_name):
        payload = data.get("payload", {})

        capabilities = {}

        for capability in payload.get("capabilities", []):
            instance = capability.get("instance")
            value = capability.get("state", {}).get("value")

            capabilities[instance] = value

        return {
            "id": payload.get("device"),
            "name": device_name,
            "online": capabilities.get("online"),
            "values": {
                "power": bool(capabilities["powerSwitch"])
                    if "powerSwitch" in capabilities else None,

                "brightness_pct": capabilities.get("brightness"),

                "color_rgb": capabilities.get("colorRgb"),

                "color_temperature_k": capabilities.get("colorTemperatureK"),

                "light_scene": capabilities.get("lightScene"),

                "diy_scene": capabilities.get("diyScene")
            }
        }
