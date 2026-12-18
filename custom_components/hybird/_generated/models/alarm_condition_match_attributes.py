from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast
import datetime






T = TypeVar("T", bound="AlarmConditionMatchAttributes")



@_attrs_define
class AlarmConditionMatchAttributes:
    """ 
        Attributes:
            subject_type (str):
            subject_id (int):
            triggered_at (datetime.datetime):
     """

    subject_type: str
    subject_id: int
    triggered_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        subject_type = self.subject_type

        subject_id = self.subject_id

        triggered_at = self.triggered_at.isoformat()


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "subject_type": subject_type,
            "subject_id": subject_id,
            "triggered_at": triggered_at,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        subject_type = d.pop("subject_type")

        subject_id = d.pop("subject_id")

        triggered_at = datetime.datetime.fromisoformat(d.pop("triggered_at"))




        alarm_condition_match_attributes = cls(
            subject_type=subject_type,
            subject_id=subject_id,
            triggered_at=triggered_at,
        )


        alarm_condition_match_attributes.additional_properties = d
        return alarm_condition_match_attributes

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
