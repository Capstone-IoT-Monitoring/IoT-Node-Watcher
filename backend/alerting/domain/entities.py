from dataclasses import dataclass
from datetime import datetime
from enum import Enum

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