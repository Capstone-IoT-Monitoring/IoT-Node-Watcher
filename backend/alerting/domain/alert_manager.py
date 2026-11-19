class AlertManager:
    def __init__(self, alert_repository):
        self._alert_repository = alert_repository
    def get_active_alerts(self):
        return self._alert_repository.find_all_active()