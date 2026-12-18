from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.breaker_list import BreakerList
from ...models.list_breakers_include_item import ListBreakersIncludeItem
from ...types import UNSET, Unset
from typing import cast



def _get_kwargs(
    *,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    include: list[ListBreakersIncludeItem] | Unset = UNSET,

) -> dict[str, Any]:
    

    

    params: dict[str, Any] = {}

    params["page[size]"] = pagesize

    params["page[number]"] = pagenumber

    json_include: list[str] | Unset = UNSET
    if not isinstance(include, Unset):
        json_include = []
        for include_item_data in include:
            include_item = include_item_data.value
            json_include.append(include_item)


    params["include"] = json_include


    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}


    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/breakers.json",
        "params": params,
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> BreakerList | None:
    if response.status_code == 200:
        response_200 = BreakerList.from_dict(response.json())



        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[BreakerList]:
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
    include: list[ListBreakersIncludeItem] | Unset = UNSET,

) -> Response[BreakerList]:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        include (list[ListBreakersIncludeItem] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[BreakerList]
     """


    kwargs = _get_kwargs(
        pagesize=pagesize,
pagenumber=pagenumber,
include=include,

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
    include: list[ListBreakersIncludeItem] | Unset = UNSET,

) -> BreakerList | None:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        include (list[ListBreakersIncludeItem] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        BreakerList
     """


    return sync_detailed(
        client=client,
pagesize=pagesize,
pagenumber=pagenumber,
include=include,

    ).parsed

async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    include: list[ListBreakersIncludeItem] | Unset = UNSET,

) -> Response[BreakerList]:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        include (list[ListBreakersIncludeItem] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[BreakerList]
     """


    kwargs = _get_kwargs(
        pagesize=pagesize,
pagenumber=pagenumber,
include=include,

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
    include: list[ListBreakersIncludeItem] | Unset = UNSET,

) -> BreakerList | None:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        include (list[ListBreakersIncludeItem] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        BreakerList
     """


    return (await asyncio_detailed(
        client=client,
pagesize=pagesize,
pagenumber=pagenumber,
include=include,

    )).parsed
