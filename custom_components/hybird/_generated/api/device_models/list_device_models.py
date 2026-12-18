from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx2

from ...client import AuthenticatedClient, Client
from ...types import Response, UNSET
from ... import errors

from ...models.device_model_list import DeviceModelList
from ...models.list_device_models_filterdevice_type_item import ListDeviceModelsFilterdeviceTypeItem
from ...types import UNSET, Unset
from typing import cast



def _get_kwargs(
    *,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    filterdevice_type: list[ListDeviceModelsFilterdeviceTypeItem] | Unset = UNSET,

) -> dict[str, Any]:
    

    

    params: dict[str, Any] = {}

    params["page[size]"] = pagesize

    params["page[number]"] = pagenumber

    json_filterdevice_type: list[str] | Unset = UNSET
    if not isinstance(filterdevice_type, Unset):
        json_filterdevice_type = []
        for filterdevice_type_item_data in filterdevice_type:
            filterdevice_type_item = filterdevice_type_item_data.value
            json_filterdevice_type.append(filterdevice_type_item)


    params["filter[device_type][]"] = json_filterdevice_type


    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}


    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/device_models.json",
        "params": params,
    }


    return _kwargs



def _parse_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> DeviceModelList | None:
    if response.status_code == 200:
        response_200 = DeviceModelList.from_dict(response.json())



        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: AuthenticatedClient | Client, response: httpx2.Response) -> Response[DeviceModelList]:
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
    filterdevice_type: list[ListDeviceModelsFilterdeviceTypeItem] | Unset = UNSET,

) -> Response[DeviceModelList]:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        filterdevice_type (list[ListDeviceModelsFilterdeviceTypeItem] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[DeviceModelList]
     """


    kwargs = _get_kwargs(
        pagesize=pagesize,
pagenumber=pagenumber,
filterdevice_type=filterdevice_type,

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
    filterdevice_type: list[ListDeviceModelsFilterdeviceTypeItem] | Unset = UNSET,

) -> DeviceModelList | None:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        filterdevice_type (list[ListDeviceModelsFilterdeviceTypeItem] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        DeviceModelList
     """


    return sync_detailed(
        client=client,
pagesize=pagesize,
pagenumber=pagenumber,
filterdevice_type=filterdevice_type,

    ).parsed

async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    pagesize: int | Unset = UNSET,
    pagenumber: int | Unset = UNSET,
    filterdevice_type: list[ListDeviceModelsFilterdeviceTypeItem] | Unset = UNSET,

) -> Response[DeviceModelList]:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        filterdevice_type (list[ListDeviceModelsFilterdeviceTypeItem] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[DeviceModelList]
     """


    kwargs = _get_kwargs(
        pagesize=pagesize,
pagenumber=pagenumber,
filterdevice_type=filterdevice_type,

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
    filterdevice_type: list[ListDeviceModelsFilterdeviceTypeItem] | Unset = UNSET,

) -> DeviceModelList | None:
    """ 
    Args:
        pagesize (int | Unset):
        pagenumber (int | Unset):
        filterdevice_type (list[ListDeviceModelsFilterdeviceTypeItem] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        DeviceModelList
     """


    return (await asyncio_detailed(
        client=client,
pagesize=pagesize,
pagenumber=pagenumber,
filterdevice_type=filterdevice_type,

    )).parsed
