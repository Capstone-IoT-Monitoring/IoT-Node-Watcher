
import os
import json
import requests
import threading

from pathlib import Path

from communication.device_communication import DeviceCommunication


class HTTPClient(DeviceCommunication):

    def __init__(self, specifications_dir):

        self.specifications_dir = Path(specifications_dir)

        self.session = requests.Session()
        self.lock = threading.Lock()

        self.specifications = {}

    def load_specification(self, vendor):
        """Load a vendor's API specification."""

        vendor = vendor.lower()

        if vendor not in self.specifications:

            path = self.specifications_dir / f"{vendor}.json"

            with open(path, "r") as file:
                self.specifications[vendor] = json.load(file)

        return self.specifications[vendor]

    def connect(self, connection):
        """Validate a device's vendor API configuration."""

        spec = self.load_specification(connection.vendor)

        if not spec.get("endpoints"):
            raise ValueError(
                f"No endpoints configured for {connection.vendor}"
            )

        if connection.vendor.lower() == "shelly" and not connection.endpoint:
            raise ValueError(
                f"Missing HTTP endpoint for {connection.device_id}"
            )

        print(
            f"[HTTP] Connected configuration: "
            f"{connection.vendor} - {connection.name}"
        )

    def _get_headers(self, spec):
        """Construct authentication headers."""

        headers = {
            "Content-Type": "application/json"
        }

        auth = spec.get("authentication", {})

        if auth.get("type") == "api_key":

            api_key = os.getenv(
                auth["environment_variable"]
            )

            if not api_key:
                raise ValueError(
                    f"Missing API key for {spec['vendor']}"
                )

            headers[auth["header"]] = api_key

        elif auth.get("type") != "none":
            raise ValueError(
                f"Unsupported authentication type: {auth['type']}"
            )

        return headers

    def _replace_parameters(self, value, parameters):

        if isinstance(value, dict):
            return {
                key: self._replace_parameters(item, parameters)
                for key, item in value.items()
            }

        if isinstance(value, list):
            return [
                self._replace_parameters(item, parameters)
                for item in value
            ]

        if isinstance(value, str):
            if value.startswith("{") and value.endswith("}"):
                parameter = value[1:-1]

                if parameter in parameters:
                    return parameters[parameter]

            return value.format(**parameters)

        return value

    def request(self, connection, endpoint_name, parameters=None):
        """Execute an HTTP request using the vendor specification."""

        parameters = parameters or {}

        spec = self.load_specification(connection.vendor)

        endpoint = spec["endpoints"][endpoint_name]

        # Device-specific parameters
        parameters = {
            **parameters,
            "device_id": connection.device_id,
            "endpoint": connection.endpoint or ""
        }

        # Construct URL
        base_url = spec["base_url"].format(**parameters)

        path = endpoint["path"].format(**parameters)

        url = base_url.rstrip("/") + "/" + path.lstrip("/") if path else base_url

        # Construct request body
        body = endpoint.get("body")

        if body is not None:
            body = self._replace_parameters(body, parameters)

        headers = self._get_headers(spec)

        # Execute request
        with self.lock:

            response = self.session.request(
                method=endpoint["method"],
                url=url,
                headers=headers,
                json=body,
                timeout=15
            )

        response.raise_for_status()

        data = response.json()

        # Validate vendor-specific response
        success = spec.get("success")

        if success:

            if data.get(success["code_field"]) != success["success_code"]:
                raise RuntimeError(
                    f"{connection.vendor} API request failed: {data}"
                )

        return data

    def get_device_data(self, connection):
        """Retrieve data from a local HTTP device."""

        data = self.request(
            connection,
            "get_device_status"
        )

        return data.get("devices", [])

    def disconnect(self):
        """Close the HTTP session."""

        self.session.close()
