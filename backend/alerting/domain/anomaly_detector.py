from typing import Optional

from domain.entities import AlertRule, AlertSeverity, Reading

# Typical operating range of common temperature/humidity sensors.
# A value outside this range cannot be real, so the sensor itself is faulty.
PHYSICAL_LIMITS: dict[str, tuple[float, float]] = {
    "temperature": (-40.0, 85.0),
    "humidity": (0.0, 100.0),
}

SENSOR_FAULT = "Sensor Fault"


class AnomalyDetector:
    """Detects sensor malfunctions: readings that are physically impossible."""

    def __init__(self, limits: Optional[dict[str, tuple[float, float]]] = None):
        self._limits = limits if limits is not None else PHYSICAL_LIMITS

    def check(self, reading: Reading) -> Optional[AlertRule]:
        """Return a 'Sensor Fault' system rule if the reading is impossible, else None."""
        limits = self._limits.get(reading.metric)
        if limits is None:
            return None  # unknown metric: no limits to judge by
        low, high = limits
        if low <= reading.value <= high:
            return None
        too_high = reading.value > high
        return AlertRule(
            id=f"fault-{reading.device_id}-{reading.metric}",
            name=SENSOR_FAULT,
            device_id=reading.device_id,
            metric=reading.metric,
            operator=">" if too_high else "<",
            threshold=high if too_high else low,
            severity=AlertSeverity.WARNING,
        )

    def limits_for(self, metric: str) -> Optional[tuple[float, float]]:
        return self._limits.get(metric)
