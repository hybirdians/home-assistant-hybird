from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.meter_relationships_controller import MeterRelationshipsController
  from ..models.meter_relationships_device_model import MeterRelationshipsDeviceModel





T = TypeVar("T", bound="MeterRelationships")



@_attrs_define
class MeterRelationships:
    """ 
        Attributes:
            controller (MeterRelationshipsController):
            device_model (MeterRelationshipsDeviceModel):
     """

    controller: MeterRelationshipsController
    device_model: MeterRelationshipsDeviceModel
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.meter_relationships_controller import MeterRelationshipsController # noqa: PLC0415
        from ..models.meter_relationships_device_model import MeterRelationshipsDeviceModel # noqa: PLC0415
        controller = self.controller.to_dict()

        device_model = self.device_model.to_dict()


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "controller": controller,
            "device_model": device_model,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.meter_relationships_controller import MeterRelationshipsController # noqa: PLC0415
        from ..models.meter_relationships_device_model import MeterRelationshipsDeviceModel # noqa: PLC0415
        d = dict(src_dict)
        controller = MeterRelationshipsController.from_dict(d.pop("controller"))




        device_model = MeterRelationshipsDeviceModel.from_dict(d.pop("device_model"))




        meter_relationships = cls(
            controller=controller,
            device_model=device_model,
        )


        meter_relationships.additional_properties = d
        return meter_relationships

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
