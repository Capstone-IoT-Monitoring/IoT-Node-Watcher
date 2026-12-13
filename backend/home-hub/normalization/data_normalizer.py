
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

