from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.breaker_set_attributes import BreakerSetAttributes
  from ..models.breaker_set_relationships import BreakerSetRelationships





T = TypeVar("T", bound="BreakerSet")



@_attrs_define
class BreakerSet:
    """ 
        Attributes:
            id (str):
            attributes (BreakerSetAttributes):
            relationships (BreakerSetRelationships):
     """

    id: str
    attributes: BreakerSetAttributes
    relationships: BreakerSetRelationships
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.breaker_set_attributes import BreakerSetAttributes # noqa: PLC0415
        from ..models.breaker_set_relationships import BreakerSetRelationships # noqa: PLC0415
        id = self.id

        attributes = self.attributes.to_dict()

        relationships = self.relationships.to_dict()


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "id": id,
            "attributes": attributes,
            "relationships": relationships,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.breaker_set_attributes import BreakerSetAttributes # noqa: PLC0415
        from ..models.breaker_set_relationships import BreakerSetRelationships # noqa: PLC0415
        d = dict(src_dict)
        id = d.pop("id")

        attributes = BreakerSetAttributes.from_dict(d.pop("attributes"))




        relationships = BreakerSetRelationships.from_dict(d.pop("relationships"))




        breaker_set = cls(
            id=id,
            attributes=attributes,
            relationships=relationships,
        )


        breaker_set.additional_properties = d
        return breaker_set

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
