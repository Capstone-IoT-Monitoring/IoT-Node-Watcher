import sqlite3
from datetime import datetime
from domain.repositories import IAlertRepository
from domain.entities import Alert, AlertSeverity, AlertStatus


class SqliteAlertRepository(IAlertRepository):
    def __init__(self, db_path: str = "alerting.db"):
        self._db_path = db_path
        # create the table once, if it doesn't exist yet
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    rule_id TEXT,
                    device_id TEXT,
                    title TEXT,
                    message TEXT,
                    value REAL,
                    severity TEXT,
                    status TEXT,
                    raised_at TEXT
                )
            """)

    def _connect(self):
        return sqlite3.connect(self._db_path)

    # UML message 8: save  (list version: self._alerts.append(alert))
    def save(self, alert: Alert) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO alerts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (alert.id, alert.rule_id, alert.device_id, alert.title, alert.message,
                 alert.value, alert.severity.value, alert.status.value,
                 alert.raised_at.isoformat()),
            )

    # UML message 7: findActive  (list version: loop + if)
    def find_active(self, rule_id: str, device_id: str):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM alerts WHERE rule_id = ? AND device_id = ? AND status = ?",
                (rule_id, device_id, AlertStatus.ACTIVE.value),
            ).fetchone()
        return self._to_alert(row) if row else None

    # UML message 12: findAllActive  (list version: [a for a in ... if ACTIVE])
    def find_all_active(self) -> list[Alert]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM alerts WHERE status = ? ORDER BY raised_at DESC",
                (AlertStatus.ACTIVE.value,),
            ).fetchall()
        return [self._to_alert(r) for r in rows]

    # a table row (tuple) → an Alert object
    def _to_alert(self, row) -> Alert:
        return Alert(
            id=row[0], rule_id=row[1], device_id=row[2], title=row[3], message=row[4],
            value=row[5], severity=AlertSeverity(row[6]), status=AlertStatus(row[7]),
            raised_at=datetime.fromisoformat(row[8]),
        )