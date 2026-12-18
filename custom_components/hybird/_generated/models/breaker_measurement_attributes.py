from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from ..types import UNSET, Unset
from typing import cast






T = TypeVar("T", bound="BreakerMeasurementAttributes")



@_attrs_define
class BreakerMeasurementAttributes:
    """ 
        Attributes:
            device_id (int):
            state (str):
            temperature_c (int):
            leakage_ma (int):
            total_active_power_w (int):
            positive_active_consumption_kwh (float):
            phase_a_voltage_v (float):
            phase_a_current_a (float):
            phase_b_voltage_v (float | None | Unset):
            phase_c_voltage_v (float | None | Unset):
            phase_b_current_a (float | None | Unset):
            phase_c_current_a (float | None | Unset):
     """

    device_id: int
    state: str
    temperature_c: int
    leakage_ma: int
    total_active_power_w: int
    positive_active_consumption_kwh: float
    phase_a_voltage_v: float
    phase_a_current_a: float
    phase_b_voltage_v: float | None | Unset = UNSET
    phase_c_voltage_v: float | None | Unset = UNSET
    phase_b_current_a: float | None | Unset = UNSET
    phase_c_current_a: float | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        device_id = self.device_id

        state = self.state

        temperature_c = self.temperature_c

        leakage_ma = self.leakage_ma

        total_active_power_w = self.total_active_power_w

        positive_active_consumption_kwh = self.positive_active_consumption_kwh

        phase_a_voltage_v = self.phase_a_voltage_v

        phase_a_current_a = self.phase_a_current_a

        phase_b_voltage_v: float | None | Unset
        if isinstance(self.phase_b_voltage_v, Unset):
            phase_b_voltage_v = UNSET
        else:
            phase_b_voltage_v = self.phase_b_voltage_v

        phase_c_voltage_v: float | None | Unset
        if isinstance(self.phase_c_voltage_v, Unset):
            phase_c_voltage_v = UNSET
        else:
            phase_c_voltage_v = self.phase_c_voltage_v

        phase_b_current_a: float | None | Unset
        if isinstance(self.phase_b_current_a, Unset):
            phase_b_current_a = UNSET
        else:
            phase_b_current_a = self.phase_b_current_a

        phase_c_current_a: float | None | Unset
        if isinstance(self.phase_c_current_a, Unset):
            phase_c_current_a = UNSET
        else:
            phase_c_current_a = self.phase_c_current_a


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "device_id": device_id,
            "state": state,
            "temperature_c": temperature_c,
            "leakage_ma": leakage_ma,
            "total_active_power_w": total_active_power_w,
            "positive_active_consumption_kwh": positive_active_consumption_kwh,
            "phase_a_voltage_v": phase_a_voltage_v,
            "phase_a_current_a": phase_a_current_a,
        })
        if phase_b_voltage_v is not UNSET:
            field_dict["phase_b_voltage_v"] = phase_b_voltage_v
        if phase_c_voltage_v is not UNSET:
            field_dict["phase_c_voltage_v"] = phase_c_voltage_v
        if phase_b_current_a is not UNSET:
            field_dict["phase_b_current_a"] = phase_b_current_a
        if phase_c_current_a is not UNSET:
            field_dict["phase_c_current_a"] = phase_c_current_a

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        device_id = d.pop("device_id")

        state = d.pop("state")

        temperature_c = d.pop("temperature_c")

        leakage_ma = d.pop("leakage_ma")

        total_active_power_w = d.pop("total_active_power_w")

        positive_active_consumption_kwh = d.pop("positive_active_consumption_kwh")

        phase_a_voltage_v = d.pop("phase_a_voltage_v")

        phase_a_current_a = d.pop("phase_a_current_a")

        def _parse_phase_b_voltage_v(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        phase_b_voltage_v = _parse_phase_b_voltage_v(d.pop("phase_b_voltage_v", UNSET))


        def _parse_phase_c_voltage_v(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        phase_c_voltage_v = _parse_phase_c_voltage_v(d.pop("phase_c_voltage_v", UNSET))


        def _parse_phase_b_current_a(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        phase_b_current_a = _parse_phase_b_current_a(d.pop("phase_b_current_a", UNSET))


        def _parse_phase_c_current_a(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        phase_c_current_a = _parse_phase_c_current_a(d.pop("phase_c_current_a", UNSET))


        breaker_measurement_attributes = cls(
            device_id=device_id,
            state=state,
            temperature_c=temperature_c,
            leakage_ma=leakage_ma,
            total_active_power_w=total_active_power_w,
            positive_active_consumption_kwh=positive_active_consumption_kwh,
            phase_a_voltage_v=phase_a_voltage_v,
            phase_a_current_a=phase_a_current_a,
            phase_b_voltage_v=phase_b_voltage_v,
            phase_c_voltage_v=phase_c_voltage_v,
            phase_b_current_a=phase_b_current_a,
            phase_c_current_a=phase_c_current_a,
        )


        breaker_measurement_attributes.additional_properties = d
        return breaker_measurement_attributes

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
