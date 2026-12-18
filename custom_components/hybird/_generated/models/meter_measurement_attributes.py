from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset







T = TypeVar("T", bound="MeterMeasurementAttributes")



@_attrs_define
class MeterMeasurementAttributes:
    """ 
        Attributes:
            device_id (int):
            sys_active_power_w (float):
            sys_power_factor (int):
            frequency_hz (float):
            positive_active_consumption_kwh (float):
     """

    device_id: int
    sys_active_power_w: float
    sys_power_factor: int
    frequency_hz: float
    positive_active_consumption_kwh: float
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        device_id = self.device_id

        sys_active_power_w = self.sys_active_power_w

        sys_power_factor = self.sys_power_factor

        frequency_hz = self.frequency_hz

        positive_active_consumption_kwh = self.positive_active_consumption_kwh


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "device_id": device_id,
            "sys_active_power_w": sys_active_power_w,
            "sys_power_factor": sys_power_factor,
            "frequency_hz": frequency_hz,
            "positive_active_consumption_kwh": positive_active_consumption_kwh,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        device_id = d.pop("device_id")

        sys_active_power_w = d.pop("sys_active_power_w")

        sys_power_factor = d.pop("sys_power_factor")

        frequency_hz = d.pop("frequency_hz")

        positive_active_consumption_kwh = d.pop("positive_active_consumption_kwh")

        meter_measurement_attributes = cls(
            device_id=device_id,
            sys_active_power_w=sys_active_power_w,
            sys_power_factor=sys_power_factor,
            frequency_hz=frequency_hz,
            positive_active_consumption_kwh=positive_active_consumption_kwh,
        )


        meter_measurement_attributes.additional_properties = d
        return meter_measurement_attributes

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
