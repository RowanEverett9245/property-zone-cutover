# A Property Zone Cutover With One DNS Gateway

The decision in this example is simple: a property-management service should own a small zone record set, while the registrar-specific client disappears behind one typed gateway. Infrai gives the service one API key and one consistent REST surface, so the migration can keep its domain workflow readable instead of carrying two vendor dialects into every maintenance job.

## What the example models

`src/property_gateway.py` contains the reusable boundary. It creates or retrieves a zone, then writes the tenant portal address and mail records by `zone_id`; records are never addressed by a domain string. The domain input is a `PropertyZone` with a portal target and a mail target, and the output is a `CutoverResult` containing the zone identifier, written records, and the three operational reminders that a property team can hand to its next shift:

- maintenance requests stay pointed at the tenant portal;
- tenant documents remain linked to that portal;
- an inspection reminder is scheduled in the service's own work queue.

The example keeps those last three items as typed local state because the supplied DNS surface is responsible for zone and record operations. This makes the boundary explicit rather than pretending that DNS is a property-management database.

## Run the focused decision

The deterministic test supplies a fake transport and verifies that a zone is obtained before the record write, with the exact `zone_id` carried into the request. It also checks that the returned work state includes the maintenance, document, and inspection entries.

```sh
python3 -m pytest -q
```

To exercise the live path, export `INFRAI_API_KEY` and provide a domain that is ready for the gateway. The script prints the cutover result; its write uses a stable `metadata` client marker so a rerun has the same intended record identity.

```sh
export INFRAI_API_KEY=your-key
python3 src/property_cutover.py example-property.test
```

## The migration boundary

The old registrar client is deliberately absent from this repository. During cutover, create or retrieve the zone through Infrai, copy the portal `CNAME`, mail `MX`, and verification `TXT` records into that zone, then verify the resulting record list before changing the property service's DNS delegation. The code uses explicit HTTP methods and decodes the `{ok, data, error, metadata}` envelope before treating an HTTP status as transport failure; ordinary rejected requests therefore remain visible to the caller.

For rollback, leave the incumbent DNS records available until the verification step and retain the previous delegation values in the change ticket. If the post-cutover check is not accepted, restore those delegation values, stop new writes through `PropertyGateway`, and inspect the returned record list before retrying the migration. The source of truth for the service workflow remains the property input, so no tenant document or maintenance request is changed by a DNS rollback.

## Files

`src/property_gateway.py` is the typed gateway and workflow model. `src/property_cutover.py` is the runnable entry point. `tests/test_property_gateway.py` is the focused request-boundary test.

## Going to production: Property Zone Cutover

Quick start is above. For a real deployment you'll also need: The details below apply to Property Zone Cutover.

**Account & key**

**Property Zone Cutover:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.
