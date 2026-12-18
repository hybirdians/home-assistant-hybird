from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from ..types import UNSET, Unset
from typing import cast

if TYPE_CHECKING:
  from ..models.breaker import Breaker
  from ..models.breaker_measurement import BreakerMeasurement
  from ..models.list_links import ListLinks





T = TypeVar("T", bound="BreakerList")



@_attrs_define
class BreakerList:
    """ 
        Attributes:
            data (list[Breaker]):
            links (ListLinks | Unset):
            included (list[BreakerMeasurement] | Unset):
     """

    data: list[Breaker]
    links: ListLinks | Unset = UNSET
    included: list[BreakerMeasurement] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.breaker import Breaker # noqa: PLC0415
        from ..models.breaker_measurement import BreakerMeasurement # noqa: PLC0415
        from ..models.list_links import ListLinks # noqa: PLC0415
        data = []
        for data_item_data in self.data:
            data_item = data_item_data.to_dict()
            data.append(data_item)



        links: dict[str, Any] | Unset = UNSET
        if not isinstance(self.links, Unset):
            links = self.links.to_dict()

        included: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.included, Unset):
            included = []
            for included_item_data in self.included:
                included_item = included_item_data.to_dict()
                included.append(included_item)




        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "data": data,
        })
        if links is not UNSET:
            field_dict["links"] = links
        if included is not UNSET:
            field_dict["included"] = included

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.breaker import Breaker # noqa: PLC0415
        from ..models.breaker_measurement import BreakerMeasurement # noqa: PLC0415
        from ..models.list_links import ListLinks # noqa: PLC0415
        d = dict(src_dict)
        data = []
        _data = d.pop("data")
        for data_item_data in (_data):
            data_item = Breaker.from_dict(data_item_data)



            data.append(data_item)


        _links = d.pop("links", UNSET)
        links: ListLinks | Unset
        if isinstance(_links,  Unset):
            links = UNSET
        else:
            links = ListLinks.from_dict(_links)




        _included = d.pop("included", UNSET)
        included: list[BreakerMeasurement] | Unset = UNSET
        if _included is not UNSET:
            included = []
            for included_item_data in _included:
                included_item = BreakerMeasurement.from_dict(included_item_data)



                included.append(included_item)


        breaker_list = cls(
            data=data,
            links=links,
            included=included,
        )


        breaker_list.additional_properties = d
        return breaker_list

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
