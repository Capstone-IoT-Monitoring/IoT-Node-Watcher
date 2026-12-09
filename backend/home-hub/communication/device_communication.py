
from abc import ABC, abstractmethod


class DeviceCommunication(ABC):

    @abstractmethod
    def connect(self, connection):
        pass

    @abstractmethod
    def disconnect(self):
        pass
