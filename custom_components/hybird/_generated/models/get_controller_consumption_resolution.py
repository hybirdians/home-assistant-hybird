from enum import StrEnum

class GetControllerConsumptionResolution(StrEnum):
    VALUE_0 = "15m"

    def __str__(self) -> str:
        return str(self.value)
