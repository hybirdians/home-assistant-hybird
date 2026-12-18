from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast
import datetime






T = TypeVar("T", bound="Consumption15M")



@_attrs_define
class Consumption15M:
    """ 
        Attributes:
            breaker_id (int):
            measured_15m (datetime.datetime):
            consumption_kwh (float):
            avg_total_active_power_w (float):
            max_leakage_ma (int):
            flip_on_count (int):
            flip_off_count (int):
     """

    breaker_id: int
    measured_15m: datetime.datetime
    consumption_kwh: float
    avg_total_active_power_w: float
    max_leakage_ma: int
    flip_on_count: int
    flip_off_count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        breaker_id = self.breaker_id

        measured_15m = self.measured_15m.isoformat()

        consumption_kwh = self.consumption_kwh

        avg_total_active_power_w = self.avg_total_active_power_w

        max_leakage_ma = self.max_leakage_ma

        flip_on_count = self.flip_on_count

        flip_off_count = self.flip_off_count


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "breaker_id": breaker_id,
            "measured_15m": measured_15m,
            "consumption_kwh": consumption_kwh,
            "avg_total_active_power_w": avg_total_active_power_w,
            "max_leakage_ma": max_leakage_ma,
            "flip_on_count": flip_on_count,
            "flip_off_count": flip_off_count,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        breaker_id = d.pop("breaker_id")

        measured_15m = datetime.datetime.fromisoformat(d.pop("measured_15m"))




        consumption_kwh = d.pop("consumption_kwh")

        avg_total_active_power_w = d.pop("avg_total_active_power_w")

        max_leakage_ma = d.pop("max_leakage_ma")

        flip_on_count = d.pop("flip_on_count")

        flip_off_count = d.pop("flip_off_count")

        consumption_15m = cls(
            breaker_id=breaker_id,
            measured_15m=measured_15m,
            consumption_kwh=consumption_kwh,
            avg_total_active_power_w=avg_total_active_power_w,
            max_leakage_ma=max_leakage_ma,
            flip_on_count=flip_on_count,
            flip_off_count=flip_off_count,
        )


        consumption_15m.additional_properties = d
        return consumption_15m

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
