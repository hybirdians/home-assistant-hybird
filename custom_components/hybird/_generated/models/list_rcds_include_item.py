from enum import StrEnum

class ListRcdsIncludeItem(StrEnum):
    LATEST_MEASUREMENT = "latest_measurement"

    def __str__(self) -> str:
        return str(self.value)
