import sqlite3
from datetime import datetime
from typing import Optional

from domain.entities import Alert, AlertSeverity, AlertStatus
from domain.repositories import IAlertRepository

OPEN_STATUSES = (AlertStatus.ACTIVE.value, AlertStatus.ACKNOWLEDGED.value)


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
                    raised_at TEXT,
                    acknowledged_at TEXT,
                    resolved_at TEXT
                )
            """)

    def _connect(self):
        return sqlite3.connect(self._db_path)

    def save(self, alert: Alert) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO alerts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (alert.id, alert.rule_id, alert.device_id, alert.title, alert.message,
                 alert.value, alert.severity.value, alert.status.value,
                 alert.raised_at.isoformat(),
                 _to_text(alert.acknowledged_at), _to_text(alert.resolved_at)),
            )

    def update(self, alert: Alert) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE alerts SET status = ?, acknowledged_at = ?, resolved_at = ? WHERE id = ?",
                (alert.status.value, _to_text(alert.acknowledged_at),
                 _to_text(alert.resolved_at), alert.id),
            )

    def find_active(self, rule_id: str, device_id: str) -> Optional[Alert]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM alerts WHERE rule_id = ? AND device_id = ? AND status IN (?, ?)",
                (rule_id, device_id, *OPEN_STATUSES),
            ).fetchone()
        return self._to_alert(row) if row else None

    def find_all_active(self) -> list[Alert]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM alerts WHERE status IN (?, ?) ORDER BY raised_at DESC",
                OPEN_STATUSES,
            ).fetchall()
        return [self._to_alert(r) for r in rows]

    def find_by_id(self, alert_id: str) -> Optional[Alert]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        return self._to_alert(row) if row else None

    # a table row (tuple) -> an Alert object
    def _to_alert(self, row) -> Alert:
        return Alert(
            id=row[0], rule_id=row[1], device_id=row[2], title=row[3], message=row[4],
            value=row[5], severity=AlertSeverity(row[6]), status=AlertStatus(row[7]),
            raised_at=datetime.fromisoformat(row[8]),
            acknowledged_at=_to_time(row[9]), resolved_at=_to_time(row[10]),
        )


def _to_text(moment: Optional[datetime]) -> Optional[str]:
    return moment.isoformat() if moment else None


def _to_time(text: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(text) if text else None
