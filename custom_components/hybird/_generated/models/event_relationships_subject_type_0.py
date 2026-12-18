from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.event_relationships_subject_type_0_data_type_0 import EventRelationshipsSubjectType0DataType0





T = TypeVar("T", bound="EventRelationshipsSubjectType0")



@_attrs_define
class EventRelationshipsSubjectType0:
    """ 
        Attributes:
            data (EventRelationshipsSubjectType0DataType0 | None):
     """

    data: EventRelationshipsSubjectType0DataType0 | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.event_relationships_subject_type_0_data_type_0 import EventRelationshipsSubjectType0DataType0 # noqa: PLC0415
        data: dict[str, Any] | None
        if isinstance(self.data, EventRelationshipsSubjectType0DataType0):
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
        from ..models.event_relationships_subject_type_0_data_type_0 import EventRelationshipsSubjectType0DataType0 # noqa: PLC0415
        d = dict(src_dict)
        def _parse_data(data: object) -> EventRelationshipsSubjectType0DataType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                data_type_0 = EventRelationshipsSubjectType0DataType0.from_dict(data)



                return data_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(EventRelationshipsSubjectType0DataType0 | None, data)

        data = _parse_data(d.pop("data"))


        event_relationships_subject_type_0 = cls(
            data=data,
        )


        event_relationships_subject_type_0.additional_properties = d
        return event_relationships_subject_type_0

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
