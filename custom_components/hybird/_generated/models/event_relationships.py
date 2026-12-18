from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.event_relationships_subject_type_0 import EventRelationshipsSubjectType0





T = TypeVar("T", bound="EventRelationships")



@_attrs_define
class EventRelationships:
    """ 
        Attributes:
            subject (EventRelationshipsSubjectType0 | None):
     """

    subject: EventRelationshipsSubjectType0 | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.event_relationships_subject_type_0 import EventRelationshipsSubjectType0 # noqa: PLC0415
        subject: dict[str, Any] | None
        if isinstance(self.subject, EventRelationshipsSubjectType0):
            subject = self.subject.to_dict()
        else:
            subject = self.subject


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "subject": subject,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.event_relationships_subject_type_0 import EventRelationshipsSubjectType0 # noqa: PLC0415
        d = dict(src_dict)
        def _parse_subject(data: object) -> EventRelationshipsSubjectType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                subject_type_0 = EventRelationshipsSubjectType0.from_dict(data)



                return subject_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(EventRelationshipsSubjectType0 | None, data)

        subject = _parse_subject(d.pop("subject"))


        event_relationships = cls(
            subject=subject,
        )


        event_relationships.additional_properties = d
        return event_relationships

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
