import json

from src.property_gateway import InfraiClient, PropertyGateway, PropertyZone


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_cutover_gets_zone_before_writing_records():
    calls = []

    def opener(request):
        calls.append((request.method, request.full_url, json.loads(request.data) if request.data else None))
        if request.method == "GET":
            return FakeResponse({"ok": True, "data": {"zone_id": "zone-17"}, "error": None, "metadata": {}})
        return FakeResponse({"ok": True, "data": {"record_id": "record-1"}, "error": None, "metadata": {}})

    result = PropertyGateway(InfraiClient("test-key", opener)).cutover(PropertyZone("oak.test", "portal.test", "mail.test"))

    assert calls[0][0:2] == ("GET", "https://api.infrai.cc/v1/dns/domain/get?domain=oak.test")
    assert all(call[2]["zone_id"] == "zone-17" for call in calls[1:])
    assert result.work_items == ("maintenance requests", "tenant documents", "inspection reminder")

