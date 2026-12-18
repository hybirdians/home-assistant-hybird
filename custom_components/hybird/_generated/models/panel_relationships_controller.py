from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.panel_relationships_controller_data_type_0 import PanelRelationshipsControllerDataType0





T = TypeVar("T", bound="PanelRelationshipsController")



@_attrs_define
class PanelRelationshipsController:
    """ 
        Attributes:
            data (None | PanelRelationshipsControllerDataType0):
     """

    data: None | PanelRelationshipsControllerDataType0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.panel_relationships_controller_data_type_0 import PanelRelationshipsControllerDataType0 # noqa: PLC0415
        data: dict[str, Any] | None
        if isinstance(self.data, PanelRelationshipsControllerDataType0):
            data = self.data.to_dict()
        else:
            data = self.data


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "data": data,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.panel_relationships_controller_data_type_0 import PanelRelationshipsControllerDataType0 # noqa: PLC0415
        d = dict(src_dict)
        def _parse_data(data: object) -> None | PanelRelationshipsControllerDataType0:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                data_type_0 = PanelRelationshipsControllerDataType0.from_dict(data)



                return data_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PanelRelationshipsControllerDataType0, data)

        data = _parse_data(d.pop("data"))


        panel_relationships_controller = cls(
            data=data,
        )


        panel_relationships_controller.additional_properties = d
        return panel_relationships_controller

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
