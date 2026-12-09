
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
    def normalize_sonoff(item_data: dict) -> dict:
        """Normalize Sonoff MQTT telemetry."""

        params = item_data.get("params", {})

        return {
            "id": item_data["deviceid"],
            "name": item_data.get("name"),
            "online": bool(item_data.get("online", False)),
            "values": {
                "temperature_c": float(
                    params["currentTemperature"]
                ),
                "humidity_pct": float(
                    params["currentHumidity"]
                )
            }
        }
