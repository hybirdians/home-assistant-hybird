from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.consumption_15m import Consumption15M
from ...models.get_controller_consumption_resolution import GetControllerConsumptionResolution
from ...types import UNSET, Unset
from typing import cast
import datetime



def _get_kwargs(
    id: int,
    *,
    resolution: GetControllerConsumptionResolution | Unset = UNSET,
    date: datetime.date | Unset = UNSET,

) -> dict[str, Any]:
    

    

    params: dict[str, Any] = {}

    json_resolution: str | Unset = UNSET
    if not isinstance(resolution, Unset):
        json_resolution = resolution.value

    params["resolution"] = json_resolution

    json_date: str | Unset = UNSET
    if not isinstance(date, Unset):
        json_date = date.isoformat()
    params["date"] = json_date


    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}


    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/controllers/{id}/consumption.json".format(id=quote(str(id), safe=""),),
        "params": params,
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> list[Consumption15M] | None:
    if response.status_code == 200:
        response_200 = []
        _response_200 = response.json()
        for response_200_item_data in (_response_200):
            response_200_item = Consumption15M.from_dict(response_200_item_data)



            response_200.append(response_200_item)

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[list[Consumption15M]]:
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
    resolution: GetControllerConsumptionResolution | Unset = UNSET,
    date: datetime.date | Unset = UNSET,

) -> Response[list[Consumption15M]]:
    """ 
    Args:
        id (int):
        resolution (GetControllerConsumptionResolution | Unset):
        date (datetime.date | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[list[Consumption15M]]
     """


    kwargs = _get_kwargs(
        id=id,
resolution=resolution,
date=date,

    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)

def sync(
    id: int,
    *,
    client: AuthenticatedClient | Client,
    resolution: GetControllerConsumptionResolution | Unset = UNSET,
    date: datetime.date | Unset = UNSET,

) -> list[Consumption15M] | None:
    """ 
    Args:
        id (int):
        resolution (GetControllerConsumptionResolution | Unset):
        date (datetime.date | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        list[Consumption15M]
     """


    return sync_detailed(
        id=id,
client=client,
resolution=resolution,
date=date,

    ).parsed

async def asyncio_detailed(
    id: int,
    *,
    client: AuthenticatedClient | Client,
    resolution: GetControllerConsumptionResolution | Unset = UNSET,
    date: datetime.date | Unset = UNSET,

) -> Response[list[Consumption15M]]:
    """ 
    Args:
        id (int):
        resolution (GetControllerConsumptionResolution | Unset):
        date (datetime.date | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[list[Consumption15M]]
     """


    kwargs = _get_kwargs(
        id=id,
resolution=resolution,
date=date,

    )

    response = await client.get_async_httpx_client().request(
        **kwargs
    )

    return _build_response(client=client, response=response)

async def asyncio(
    id: int,
    *,
    client: AuthenticatedClient | Client,
    resolution: GetControllerConsumptionResolution | Unset = UNSET,
    date: datetime.date | Unset = UNSET,

) -> list[Consumption15M] | None:
    """ 
    Args:
        id (int):
        resolution (GetControllerConsumptionResolution | Unset):
        date (datetime.date | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        list[Consumption15M]
     """


    return (await asyncio_detailed(
        id=id,
client=client,
resolution=resolution,
date=date,

    )).parsed
