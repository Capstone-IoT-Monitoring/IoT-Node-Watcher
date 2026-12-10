from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

@dataclass
class Reading:
    device_id: str
    metric: str
    value: float
    timestamp: datetime
class AlertSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
@dataclass
class AlertRule:
    id: str               
    name: str             
    device_id: str        
    metric: str           
    operator: str
    threshold: float
    severity: AlertSeverity
    enabled: bool = True 
class AlertStatus(str, Enum):
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
@dataclass
class Alert:
    id: str
    rule_id: str
    device_id: str
    title: str                         
    message: str                       
    value: float                       
    severity: AlertSeverity
    status: AlertStatus
    raised_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
