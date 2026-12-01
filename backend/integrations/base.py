from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseIntegrationProvider(ABC):
    provider_name: str = "mock"

    @abstractmethod
    def health(self) -> Dict[str, Any]:
        raise NotImplementedError