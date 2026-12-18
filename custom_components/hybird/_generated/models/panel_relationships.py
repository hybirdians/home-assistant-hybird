from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, BinaryIO, TextIO, TYPE_CHECKING, Generator

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

from typing import cast

if TYPE_CHECKING:
  from ..models.panel_relationships_account import PanelRelationshipsAccount
  from ..models.panel_relationships_controller import PanelRelationshipsController
  from ..models.panel_relationships_current_health_report import PanelRelationshipsCurrentHealthReport
  from ..models.panel_relationships_site import PanelRelationshipsSite





T = TypeVar("T", bound="PanelRelationships")



@_attrs_define
class PanelRelationships:
    """ 
        Attributes:
            account (PanelRelationshipsAccount):
            site (PanelRelationshipsSite):
            controller (PanelRelationshipsController):
            current_health_report (PanelRelationshipsCurrentHealthReport):
     """

    account: PanelRelationshipsAccount
    site: PanelRelationshipsSite
    controller: PanelRelationshipsController
    current_health_report: PanelRelationshipsCurrentHealthReport
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)





    def to_dict(self) -> dict[str, Any]:
        from ..models.panel_relationships_account import PanelRelationshipsAccount # noqa: PLC0415
        from ..models.panel_relationships_controller import PanelRelationshipsController # noqa: PLC0415
        from ..models.panel_relationships_current_health_report import PanelRelationshipsCurrentHealthReport # noqa: PLC0415
        from ..models.panel_relationships_site import PanelRelationshipsSite # noqa: PLC0415
        account = self.account.to_dict()

        site = self.site.to_dict()

        controller = self.controller.to_dict()

        current_health_report = self.current_health_report.to_dict()


        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({
            "account": account,
            "site": site,
            "controller": controller,
            "current_health_report": current_health_report,
        })

        return field_dict



    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.panel_relationships_account import PanelRelationshipsAccount # noqa: PLC0415
        from ..models.panel_relationships_controller import PanelRelationshipsController # noqa: PLC0415
        from ..models.panel_relationships_current_health_report import PanelRelationshipsCurrentHealthReport # noqa: PLC0415
        from ..models.panel_relationships_site import PanelRelationshipsSite # noqa: PLC0415
        d = dict(src_dict)
        account = PanelRelationshipsAccount.from_dict(d.pop("account"))




        site = PanelRelationshipsSite.from_dict(d.pop("site"))




        controller = PanelRelationshipsController.from_dict(d.pop("controller"))




        current_health_report = PanelRelationshipsCurrentHealthReport.from_dict(d.pop("current_health_report"))




        panel_relationships = cls(
            account=account,
            site=site,
            controller=controller,
            current_health_report=current_health_report,
        )


        panel_relationships.additional_properties = d
        return panel_relationships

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
