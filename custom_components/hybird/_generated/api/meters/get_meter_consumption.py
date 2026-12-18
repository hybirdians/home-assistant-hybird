from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.get_meter_consumption_resolution import GetMeterConsumptionResolution
from ...models.meter_consumption_15m import MeterConsumption15M
from ...types import UNSET, Unset
from typing import cast



def _get_kwargs(
    id: int,
    *,
    resolution: GetMeterConsumptionResolution | Unset = UNSET,

) -> dict[str, Any]:
    

    

    params: dict[str, Any] = {}

    json_resolution: str | Unset = UNSET
    if not isinstance(resolution, Unset):
        json_resolution = resolution.value

    params["resolution"] = json_resolution


    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}


    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/meters/{id}/consumption.json".format(id=quote(str(id), safe=""),),
        "params": params,
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> list[MeterConsumption15M] | None:
    if response.status_code == 200:
        response_200 = []
        _response_200 = response.json()
        for response_200_item_data in (_response_200):
            response_200_item = MeterConsumption15M.from_dict(response_200_item_data)



            response_200.append(response_200_item)

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[list[MeterConsumption15M]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    id: int,
    *,
    client: AuthenticatedClient | Client,
    resolution: GetMeterConsumptionResolution | Unset = UNSET,

) -> Response[list[MeterConsumption15M]]:
    """ 
    Args:
        id (int):
        resolution (GetMeterConsumptionResolution | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[list[MeterConsumption15M]]
     """


    kwargs = _get_kwargs(
        id=id,
resolution=resolution,

    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)

def sync(
    id: int,
    *,
    client: AuthenticatedClient | Client,
    resolution: GetMeterConsumptionResolution | Unset = UNSET,

) -> list[MeterConsumption15M] | None:
    """ 
    Args:
        id (int):
        resolution (GetMeterConsumptionResolution | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        list[MeterConsumption15M]
     """


    return sync_detailed(
        id=id,
client=client,
resolution=resolution,

    ).parsed

async def asyncio_detailed(
    id: int,
    *,
    client: AuthenticatedClient | Client,
    resolution: GetMeterConsumptionResolution | Unset = UNSET,

) -> Response[list[MeterConsumption15M]]:
    """ 
    Args:
        id (int):
        resolution (GetMeterConsumptionResolution | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[list[MeterConsumption15M]]
     """


    kwargs = _get_kwargs(
        id=id,
resolution=resolution,

    )

    response = await client.get_async_httpx_client().request(
        **kwargs
    )

    return _build_response(client=client, response=response)

async def asyncio(
    id: int,
    *,
    client: AuthenticatedClient | Client,
    resolution: GetMeterConsumptionResolution | Unset = UNSET,

) -> list[MeterConsumption15M] | None:
    """ 
    Args:
        id (int):
        resolution (GetMeterConsumptionResolution | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        list[MeterConsumption15M]
     """


    return (await asyncio_detailed(
        id=id,
client=client,
resolution=resolution,

    )).parsed
