"""Write the part of the Hybird customer API that this integration reads.

`api/openapi.yaml` is an allowlist: the operations, parameters and fields named below
and nothing else, with no descriptions, examples or vendor extensions. The API client
is generated from it, so an API change that does not touch one of these fields changes
nothing here, and one that removes a field stops this script.

Usage:
    python tools/api_contract.py SOURCE

SOURCE is the customer API's OpenAPI document as a file. Every Hybird account serves it
at https://<account>.hybird.energy/api/v1/openapi.yaml to its own API tokens.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

import yaml

OUTPUT = Path(__file__).resolve().parent.parent / "api/openapi.yaml"

type Fields = dict[str, Fields | None]


def _fields(*names: str, **nested: Fields) -> Fields:
    return {**dict.fromkeys(names), **nested}


TO_ONE = _fields(data=_fields("id"))
PAGE = {"page[size]": None, "page[number]": None}

PHASES = ("a", "b", "c")

SITE = _fields("id", attributes=_fields("name"))
PANEL = _fields(
    "id",
    attributes=_fields("name"),
    relationships=_fields(
        account=TO_ONE,
        site=TO_ONE,
        controller=TO_ONE,
        current_health_report=_fields(meta=_fields("status", "score")),
    ),
)
CONTROLLER = _fields("id", attributes=_fields("name", "uuid", "last_seen_at"))
BREAKER_SET = _fields(
    "id",
    attributes=_fields("name", "virtual_meter"),
    relationships=_fields(breakers=TO_ONE),
)
DEVICE = _fields(
    "id",
    attributes=_fields("name"),
    relationships=_fields(controller=TO_ONE, device_model=TO_ONE),
)
DEVICE_MODEL = _fields("id", attributes=_fields("name", "current_rating"))
BREAKER_MEASUREMENT = _fields(
    attributes=_fields(
        "device_id",
        "state",
        "temperature_c",
        "leakage_ma",
        "total_active_power_w",
        "positive_active_consumption_kwh",
        *(f"phase_{phase}_voltage_v" for phase in PHASES),
        *(f"phase_{phase}_current_a" for phase in PHASES),
    )
)
METER_MEASUREMENT = _fields(
    attributes=_fields(
        "device_id",
        "sys_active_power_w",
        "sys_power_factor",
        "frequency_hz",
        "positive_active_consumption_kwh",
    )
)
RCD_MEASUREMENT = _fields(attributes=_fields("device_id", "state"))
EVENT = _fields(
    "id",
    attributes=_fields(
        "event_type", "created_at", "panel_id", "reason", "message", "messages"
    ),
    relationships=_fields(subject=_fields(data=_fields("id", "type"))),
)
ALARM = _fields("id", attributes=_fields("name"), meta=_fields("triggered"))
ALARM_MATCH = _fields(attributes=_fields("subject_type", "subject_id", "triggered_at"))


class ContractError(Exception):
    """The source document no longer offers something the integration reads."""


def _list_of(
    item: str, fields: Fields, *, included: tuple[str, Fields] | None = None
) -> dict[str, Any]:
    return {"list": item, "fields": fields, "included": included}


# path -> operationId, query parameters (with the values used, if limited) and response.
OPERATIONS: dict[str, dict[str, Any]] = {
    "/principal.json": {"id": "getPrincipal", "response": {"empty": "Principal"}},
    "/account.json": {
        "id": "getAccount",
        "response": {"item": "Account", "fields": _fields("id")},
    },
    "/sites.json": {
        "id": "listSites",
        "query": PAGE,
        "response": _list_of("Site", SITE),
    },
    "/panels.json": {
        "id": "listPanels",
        "query": PAGE,
        "response": _list_of("Panel", PANEL),
    },
    "/panels/{id}/events.json": {
        "id": "listPanelEvents",
        "query": {"page[size]": None},
        "response": _list_of("Event", EVENT),
    },
    "/controllers.json": {
        "id": "listControllers",
        "query": PAGE,
        "response": _list_of("Controller", CONTROLLER),
    },
    "/breakers.json": {
        "id": "listBreakers",
        "query": {**PAGE, "include": ["latest_measurement"]},
        "response": _list_of(
            "Breaker", DEVICE, included=("BreakerMeasurement", BREAKER_MEASUREMENT)
        ),
    },
    "/meters.json": {
        "id": "listMeters",
        "query": {**PAGE, "include": ["latest_measurement"]},
        "response": _list_of(
            "Meter", DEVICE, included=("MeterMeasurement", METER_MEASUREMENT)
        ),
    },
    "/rcds.json": {
        "id": "listRcds",
        "query": {**PAGE, "include": ["latest_measurement"]},
        "response": _list_of(
            "Rcd", DEVICE, included=("RcdMeasurement", RCD_MEASUREMENT)
        ),
    },
    "/device_models.json": {
        "id": "listDeviceModels",
        "query": {**PAGE, "filter[device_type][]": ["rcbo", "mcb", "rcd", "em"]},
        "response": _list_of("DeviceModel", DEVICE_MODEL),
    },
    "/breaker_sets.json": {
        "id": "listBreakerSets",
        "query": PAGE,
        "response": _list_of("BreakerSet", BREAKER_SET),
    },
    "/events.json": {
        "id": "listEvents",
        "query": {**PAGE, "filter[account_id]": None},
        "response": _list_of("Event", EVENT),
    },
    "/alarms.json": {
        "id": "listAlarms",
        "query": PAGE,
        "response": _list_of("Alarm", ALARM),
    },
    "/alarms/{id}/condition_matches.json": {
        "id": "listAlarmConditionMatches",
        "response": _list_of("AlarmConditionMatch", ALARM_MATCH),
    },
    "/controllers/{id}/consumption.json": {
        "id": "getControllerConsumption",
        "query": {"resolution": ["15m"], "date": None},
        "response": {
            "rows": "Consumption15m",
            "fields": _fields(
                "breaker_id",
                "measured_15m",
                "consumption_kwh",
                "avg_total_active_power_w",
                "max_leakage_ma",
                "flip_on_count",
                "flip_off_count",
            ),
        },
    },
    "/meters/{id}/consumption.json": {
        "id": "getMeterConsumption",
        "query": {"resolution": ["15m"]},
        "response": {
            "rows": "MeterConsumption15m",
            "fields": _fields(
                "meter_id", "measured_15m", "consumption_kwh", "max_phase_a_current_a"
            ),
        },
    },
}


class Projector:
    """Copies the named parts of one OpenAPI document."""

    def __init__(self, source: dict[str, Any]) -> None:
        """Initialize with the source document."""
        self._source = source

    def contract(self) -> dict[str, Any]:
        """Return the reduced document."""
        schemas: dict[str, Any] = {}
        paths = {
            path: {"get": self._operation(path, operation, schemas)}
            for path, operation in OPERATIONS.items()
        }
        return {
            "openapi": "3.0.4",
            "info": {"title": "Hybird customer API", "version": "1"},
            "servers": [{"url": "/api/v1"}],
            "security": [{"bearerAuth": []}],
            "paths": paths,
            "components": {
                "securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer"}},
                "schemas": dict(sorted(schemas.items())),
            },
        }

    def _operation(
        self, path: str, operation: dict[str, Any], schemas: dict[str, Any]
    ) -> dict[str, Any]:
        item = self._source["paths"].get(path)
        if item is None or "get" not in item:
            raise ContractError(f"GET {path} is gone")
        source = item["get"]
        if marker := next((key for key in source if key.startswith("x-")), None):
            raise ContractError(
                f"GET {path} is marked {marker}, so it is not for everyone"
            )
        declared = {
            parameter["name"]: parameter
            for raw in [*item.get("parameters", []), *source.get("parameters", [])]
            for parameter in [self._resolve(raw)]
        }
        wanted = dict(operation.get("query", {}))
        if "{id}" in path:
            wanted = {"id": None, **wanted}
        return {
            "operationId": operation["id"],
            "tags": [path.strip("/").split("/")[0].removesuffix(".json")],
            "parameters": [
                self._parameter(path, name, values, declared)
                for name, values in wanted.items()
            ],
            "responses": {
                "200": {
                    "description": "OK",
                    "content": {
                        "application/json": {
                            "schema": self._response(operation["response"], schemas)
                        }
                    },
                }
            },
        }

    def _parameter(
        self,
        path: str,
        name: str,
        values: list[str] | None,
        declared: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        if name not in declared:
            raise ContractError(f"GET {path} lost the parameter {name}")
        parameter = declared[name]
        schema = self._resolve(parameter["schema"])
        if schema.get("type") == "array":
            items = self._leaf(schema["items"], f"{path} {name}", values)
            result: dict[str, Any] = {"type": "array", "items": items}
        else:
            result = self._leaf(schema, f"{path} {name}", values)
        return {
            key: value
            for key, value in {
                "name": name,
                "in": parameter["in"],
                "required": parameter.get("required"),
                "schema": result,
                "style": parameter.get("style"),
                "explode": parameter.get("explode"),
            }.items()
            if value is not None
        }

    def _response(
        self, response: dict[str, Any], schemas: dict[str, Any]
    ) -> dict[str, Any]:
        if name := response.get("empty"):
            schemas[name] = {"type": "object"}
            return {"$ref": f"#/components/schemas/{name}"}
        if name := response.get("rows"):
            schemas[name] = self._named(name, response["fields"])
            return {
                "type": "array",
                "items": {"$ref": f"#/components/schemas/{name}"},
            }
        if name := response.get("item"):
            schemas[name] = self._named(name, response["fields"])
            schemas[f"{name}Item"] = {
                "type": "object",
                "required": ["data"],
                "properties": {"data": {"$ref": f"#/components/schemas/{name}"}},
            }
            return {"$ref": f"#/components/schemas/{name}Item"}
        name = response["list"]
        schemas[name] = self._named(name, response["fields"])
        properties: dict[str, Any] = {
            "data": {
                "type": "array",
                "items": {"$ref": f"#/components/schemas/{name}"},
            },
            "links": {"$ref": "#/components/schemas/ListLinks"},
        }
        schemas["ListLinks"] = {
            "type": "object",
            "properties": {"next": {"type": "string", "nullable": True}},
        }
        if included := response.get("included"):
            included_name, fields = included
            schemas[included_name] = self._named(included_name, fields)
            properties["included"] = {
                "type": "array",
                "items": {"$ref": f"#/components/schemas/{included_name}"},
            }
        schemas[f"{name}List"] = {
            "type": "object",
            "required": ["data"],
            "properties": properties,
        }
        return {"$ref": f"#/components/schemas/{name}List"}

    def _named(self, name: str, fields: Fields) -> dict[str, Any]:
        if name not in self._source["components"]["schemas"]:
            raise ContractError(f"The schema {name} is gone")
        return self._object({"$ref": f"#/components/schemas/{name}"}, fields, name)

    def _object(self, schema: Any, fields: Fields, where: str) -> dict[str, Any]:
        """Copy the named fields of an object, or of the items of an array."""
        resolved = self._resolve(schema)
        if resolved.get("type") == "array":
            return {
                "type": "array",
                "items": self._object(resolved["items"], fields, where),
            }
        properties, required = self._members(schema)
        result: dict[str, Any] = {"type": "object", "properties": {}}
        if resolved.get("nullable"):
            result["nullable"] = True
        for name, nested in fields.items():
            if name not in properties:
                raise ContractError(f"{where}.{name} is gone")
            result["properties"][name] = (
                self._leaf(properties[name], f"{where}.{name}")
                if nested is None
                else self._object(properties[name], nested, f"{where}.{name}")
            )
        if kept := [name for name in fields if name in required]:
            result["required"] = kept
        return result

    def _leaf(
        self, schema: Any, where: str, values: list[str] | None = None
    ) -> dict[str, Any]:
        """Copy a scalar's type.

        Enums are left out of responses, so a value added to the API later still
        parses; `values` names the ones a parameter is called with.
        """
        resolved = self._resolve(schema)
        if resolved.get("type") == "array":
            return {"type": "array", "items": self._leaf(resolved["items"], where)}
        if "type" not in resolved or resolved["type"] == "object":
            raise ContractError(f"{where} is not a plain value any more")
        result = {
            key: resolved[key]
            for key in ("type", "format", "nullable")
            if key in resolved
        }
        if values is not None:
            if missing := set(values) - set(resolved.get("enum", [])):
                raise ContractError(f"{where} no longer accepts {sorted(missing)}")
            result["enum"] = values
        return result

    def _resolve(self, schema: Any) -> dict[str, Any]:
        """Follow references and merge `allOf`."""
        if "$ref" in schema:
            section, name = schema["$ref"].removeprefix("#/components/").split("/")
            return self._resolve(self._source["components"][section][name])
        if "allOf" not in schema:
            return schema
        rest = {key: value for key, value in schema.items() if key != "allOf"}
        merged: dict[str, Any] = {}
        for part in [*(self._resolve(part) for part in schema["allOf"]), rest]:
            properties = {**merged.get("properties", {}), **part.get("properties", {})}
            required = [*merged.get("required", []), *part.get("required", [])]
            merged.update(part)
            if properties:
                merged["properties"] = properties
            if required:
                merged["required"] = required
        return merged

    def _members(self, schema: Any) -> tuple[dict[str, Any], set[str]]:
        """Return an object's properties and which are always there.

        For a union, that is every variant's properties, and the ones required by all.
        """
        resolved = self._resolve(schema)
        variants = resolved.get("oneOf") or resolved.get("anyOf")
        if not variants:
            return resolved.get("properties", {}), set(resolved.get("required", []))
        members = [self._members(variant) for variant in variants]
        properties: dict[str, Any] = {}
        for variant_properties, _ in members:
            for name, value in variant_properties.items():
                properties.setdefault(name, value)
        return properties, set.intersection(*(required for _, required in members))


def main() -> int:
    """Project the source document and write the contract."""
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    source = yaml.safe_load(Path(sys.argv[1]).read_text())
    try:
        contract = Projector(source).contract()
    except ContractError as err:
        print(f"The API no longer fits this integration: {err}", file=sys.stderr)
        return 1
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(yaml.safe_dump(contract, sort_keys=False, width=88))
    print(f"Wrote {OUTPUT.relative_to(Path.cwd())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
