"""Typed property DNS cutover boundary."""

from dataclasses import dataclass
import json
import os
import time
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """A business response returned in the gateway envelope."""

    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class PropertyZone:
    domain: str
    portal_target: str
    mail_target: str


@dataclass(frozen=True)
class CutoverResult:
    zone_id: str
    records: tuple[dict[str, Any], ...]
    work_items: tuple[str, ...]


class InfraiClient:
    """Small JSON client that preserves the gateway response contract."""

    def __init__(self, api_key: str, opener: Callable[..., Any] = urlopen) -> None:
        self.api_key = api_key
        self.opener = opener

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        query = ""
        if method in {"GET", "DELETE"} and payload:
            query = "?" + "&".join(f"{key}={value}" for key, value in payload.items())
        request = Request(
            f"https://api.infrai.cc{path}{query}",
            data=body,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method=method,
        )
        for attempt in range(3):
            try:
                response = self.opener(request)
                status = response.status
                raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
            except URLError as error:
                if attempt == 2:
                    raise RuntimeError(f"transport error: {error}") from error
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status == 429:
                time.sleep(2**attempt)
                continue
            return envelope
        raise RuntimeError("request retry limit reached")


class PropertyGateway:
    def __init__(self, client: InfraiClient) -> None:
        self.client = client

    def cutover(self, zone: PropertyZone) -> CutoverResult:
        # The canonical capability is infrai.dns.domain.get.
        try:
            data = self.client.request("GET", "/v1/dns/domain/get", {"domain": zone.domain})["data"]
            zone_id = data["zone_id"]
        except InfraiError:
            data = self.client.request("POST", "/v1/dns/domain/add", {"domain": zone.domain})["data"]
            zone_id = data["zone_id"]
        records = (
            {"zone_id": zone_id, "record_type": "CNAME", "name": "portal", "content": zone.portal_target, "metadata": {"client": "property-cutover"}},
            {"zone_id": zone_id, "record_type": "MX", "name": "@", "content": zone.mail_target, "priority": 10, "metadata": {"client": "property-cutover"}},
            {"zone_id": zone_id, "record_type": "TXT", "name": "_property", "content": "tenant-documents", "metadata": {"client": "property-cutover"}},
        )
        written = tuple(self.client.request("PUT", "/v1/dns/record/upsert", record)["data"] for record in records)
        return CutoverResult(zone_id, written, ("maintenance requests", "tenant documents", "inspection reminder"))


def live_gateway() -> PropertyGateway:
    key = os.environ["INFRAI_API_KEY"]
    return PropertyGateway(InfraiClient(key))

