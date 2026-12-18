from enum import StrEnum

class ListMetersIncludeItem(StrEnum):
    LATEST_MEASUREMENT = "latest_measurement"

    def __str__(self) -> str:
        return str(self.value)
