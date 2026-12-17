import pytest

from common.validation import validate
from conftest import example


@pytest.mark.parametrize("name,schema", [
    ("requests.create.request", "request.schema.json#/$defs/create"),
    ("requests.create.response", "request.schema.json#/$defs/entity"),
    ("requests.get.response", "request.schema.json#/$defs/entity"),
    ("requests.verification.request", "request.schema.json#/$defs/verification"),
    ("donations.create.request", "donation.schema.json#/$defs/create"),
    ("donations.create.response", "donation.schema.json#/$defs/entity"),
    ("deliveries.create.request", "delivery.schema.json#/$defs/create"),
    ("deliveries.status.request", "delivery.schema.json#/$defs/status_update"),
    ("deliveries.get.response", "delivery.schema.json#/$defs/entity"),
    ("allocations.simulate.response", "allocation.output.schema.json"),
])
def test_example_matches_schema(name, schema):
    data = example(name)
    validate(data["data"] if name.endswith("response") else data, schema)
