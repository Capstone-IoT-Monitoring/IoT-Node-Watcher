class AlertNotFound(Exception):
    """No alert with this id exists."""


class InvalidAlertTransition(Exception):
    """The alert's current status does not allow this change (e.g. acknowledging a RESOLVED alert)."""
