from enum import StrEnum

class ListDeviceModelsFilterdeviceTypeItem(StrEnum):
    EM = "em"
    MCB = "mcb"
    RCBO = "rcbo"
    RCD = "rcd"

    def __str__(self) -> str:
        return str(self.value)
