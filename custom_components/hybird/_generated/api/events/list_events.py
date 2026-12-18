from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.event_list import EventList
from ...types import UNSET, Unset
from typing import cast



def _get_kwargs(
    *,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    filteraccount_id: int | Unset = UNSET,

) -> dict[str, Any]:
    

    

    params: dict[str, Any] = {}

    params["page[size]"] = pagesize

    params["page[number]"] = pagenumber

    params["filter[account_id]"] = filteraccount_id


    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}


    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/events.json",
        "params": params,
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> EventList | None:
    if response.status_code == 200:
        response_200 = EventList.from_dict(response.json())



        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[EventList]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    filteraccount_id: int | Unset = UNSET,

) -> Response[EventList]:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        filteraccount_id (int | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[EventList]
     """


    kwargs = _get_kwargs(
        pagesize=pagesize,
pagenumber=pagenumber,
filteraccount_id=filteraccount_id,

    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)

def sync(
    *,
    client: AuthenticatedClient | Client,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    filteraccount_id: int | Unset = UNSET,

) -> EventList | None:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        filteraccount_id (int | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        EventList
     """


    return sync_detailed(
        client=client,
pagesize=pagesize,
pagenumber=pagenumber,
filteraccount_id=filteraccount_id,

    ).parsed

async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    filteraccount_id: int | Unset = UNSET,

) -> Response[EventList]:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        filteraccount_id (int | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[EventList]
     """


    kwargs = _get_kwargs(
        pagesize=pagesize,
pagenumber=pagenumber,
filteraccount_id=filteraccount_id,

    )

    response = await client.get_async_httpx_client().request(
        **kwargs
    )

    return _build_response(client=client, response=response)

async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    filteraccount_id: int | Unset = UNSET,

) -> EventList | None:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        filteraccount_id (int | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        EventList
     """


    return (await asyncio_detailed(
        client=client,
pagesize=pagesize,
pagenumber=pagenumber,
filteraccount_id=filteraccount_id,

    )).parsed
