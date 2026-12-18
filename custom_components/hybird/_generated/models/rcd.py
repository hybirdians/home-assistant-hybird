from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.rcd_attributes import RcdAttributes
  from ..models.rcd_relationships import RcdRelationships





T = TypeVar("T", bound="Rcd")



@_attrs_define
class Rcd:
    """ 
        Attributes:
            id (str):
            attributes (RcdAttributes):
            relationships (RcdRelationships):
     """

    id: str
    attributes: RcdAttributes
    relationships: RcdRelationships
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.rcd_attributes import RcdAttributes # noqa: PLC0415
        from ..models.rcd_relationships import RcdRelationships # noqa: PLC0415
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
        from ..models.rcd_attributes import RcdAttributes # noqa: PLC0415
        from ..models.rcd_relationships import RcdRelationships # noqa: PLC0415
        d = dict(src_dict)
        id = d.pop("id")

        attributes = RcdAttributes.from_dict(d.pop("attributes"))




        relationships = RcdRelationships.from_dict(d.pop("relationships"))




        rcd = cls(
            id=id,
            attributes=attributes,
            relationships=relationships,
        )


        rcd.additional_properties = d
        return rcd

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
