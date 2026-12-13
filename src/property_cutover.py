import json
import sys

from property_gateway import PropertyZone, live_gateway


def main() -> None:
    domain = sys.argv[1] if len(sys.argv) > 1 else "property.example"
    result = live_gateway().cutover(PropertyZone(domain, "portal.property.example", "mail.property.example"))
    print(json.dumps({"zone_id": result.zone_id, "records": result.records, "work_items": result.work_items}, indent=2))


if __name__ == "__main__":
    main()

