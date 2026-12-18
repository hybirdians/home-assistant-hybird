from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.panel_relationships_current_health_report_meta_type_0 import PanelRelationshipsCurrentHealthReportMetaType0





T = TypeVar("T", bound="PanelRelationshipsCurrentHealthReport")



@_attrs_define
class PanelRelationshipsCurrentHealthReport:
    """ 
        Attributes:
            meta (None | PanelRelationshipsCurrentHealthReportMetaType0):
     """

    meta: None | PanelRelationshipsCurrentHealthReportMetaType0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.panel_relationships_current_health_report_meta_type_0 import PanelRelationshipsCurrentHealthReportMetaType0 # noqa: PLC0415
        meta: dict[str, Any] | None
        if isinstance(self.meta, PanelRelationshipsCurrentHealthReportMetaType0):
            meta = self.meta.to_dict()
        else:
            meta = self.meta


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "meta": meta,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.panel_relationships_current_health_report_meta_type_0 import PanelRelationshipsCurrentHealthReportMetaType0 # noqa: PLC0415
        d = dict(src_dict)
        def _parse_meta(data: object) -> None | PanelRelationshipsCurrentHealthReportMetaType0:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                meta_type_0 = PanelRelationshipsCurrentHealthReportMetaType0.from_dict(data)



                return meta_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PanelRelationshipsCurrentHealthReportMetaType0, data)

        meta = _parse_meta(d.pop("meta"))


        panel_relationships_current_health_report = cls(
            meta=meta,
        )


        panel_relationships_current_health_report.additional_properties = d
        return panel_relationships_current_health_report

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
