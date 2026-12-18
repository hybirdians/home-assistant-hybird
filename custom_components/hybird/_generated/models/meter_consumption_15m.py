from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast
import datetime






T = TypeVar("T", bound="MeterConsumption15M")



@_attrs_define
class MeterConsumption15M:
    """ 
        Attributes:
            meter_id (int):
            measured_15m (datetime.datetime):
            consumption_kwh (float):
            max_phase_a_current_a (float):
     """

    meter_id: int
    measured_15m: datetime.datetime
    consumption_kwh: float
    max_phase_a_current_a: float
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        meter_id = self.meter_id

        measured_15m = self.measured_15m.isoformat()

        consumption_kwh = self.consumption_kwh

        max_phase_a_current_a = self.max_phase_a_current_a


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "meter_id": meter_id,
            "measured_15m": measured_15m,
            "consumption_kwh": consumption_kwh,
            "max_phase_a_current_a": max_phase_a_current_a,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        meter_id = d.pop("meter_id")

        measured_15m = datetime.datetime.fromisoformat(d.pop("measured_15m"))




        consumption_kwh = d.pop("consumption_kwh")

        max_phase_a_current_a = d.pop("max_phase_a_current_a")

        meter_consumption_15m = cls(
            meter_id=meter_id,
            measured_15m=measured_15m,
            consumption_kwh=consumption_kwh,
            max_phase_a_current_a=max_phase_a_current_a,
        )


        meter_consumption_15m.additional_properties = d
        return meter_consumption_15m

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
