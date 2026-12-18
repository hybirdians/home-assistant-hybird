from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from ..types import UNSET, Unset
from typing import cast
import datetime






T = TypeVar("T", bound="EventAttributes")



@_attrs_define
class EventAttributes:
    """ 
        Attributes:
            event_type (str):
            created_at (datetime.datetime):
            panel_id (int | None):
            reason (None | str | Unset):
            message (str | Unset):
            messages (list[str] | Unset):
     """

    event_type: str
    created_at: datetime.datetime
    panel_id: int | None
    reason: None | str | Unset = UNSET
    message: str | Unset = UNSET
    messages: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        event_type = self.event_type

        created_at = self.created_at.isoformat()

        panel_id: int | None
        panel_id = self.panel_id

        reason: None | str | Unset
        if isinstance(self.reason, Unset):
            reason = UNSET
        else:
            reason = self.reason

        message = self.message

        messages: list[str] | Unset = UNSET
        if not isinstance(self.messages, Unset):
            messages = self.messages




        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "event_type": event_type,
            "created_at": created_at,
            "panel_id": panel_id,
        })
        if reason is not UNSET:
            field_dict["reason"] = reason
        if message is not UNSET:
            field_dict["message"] = message
        if messages is not UNSET:
            field_dict["messages"] = messages

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        event_type = d.pop("event_type")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))




        def _parse_panel_id(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        panel_id = _parse_panel_id(d.pop("panel_id"))


        def _parse_reason(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        reason = _parse_reason(d.pop("reason", UNSET))


        message = d.pop("message", UNSET)

        messages = cast(list[str], d.pop("messages", UNSET))


        event_attributes = cls(
            event_type=event_type,
            created_at=created_at,
            panel_id=panel_id,
            reason=reason,
            message=message,
            messages=messages,
        )


        event_attributes.additional_properties = d
        return event_attributes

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
