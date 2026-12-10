from __future__ import annotations

from types import SimpleNamespace

import pytest

from libs.ragcommon.qdrant import set_live_alias


class FakeQdrant:
    def __init__(self, current: str | None) -> None:
        aliases = (
            [SimpleNamespace(alias_name="policies_live", collection_name=current)]
            if current
            else []
        )
        self.aliases = SimpleNamespace(aliases=aliases)
        self.operations = []

    def get_aliases(self):
        return self.aliases

    def update_collection_aliases(self, *, change_aliases_operations):
        self.operations.append(change_aliases_operations)


@pytest.mark.req("R04.b")
def test_alias_swap_deletes_and_creates_alias_in_one_atomic_request():
    client = FakeQdrant("policies__c512_o10")

    set_live_alias(client, "policies__c256_o10")

    assert len(client.operations) == 1
    operations = client.operations[0]
    assert len(operations) == 2
    assert operations[0].delete_alias.alias_name == "policies_live"
    assert operations[1].create_alias.collection_name == "policies__c256_o10"


def test_alias_is_not_modified_when_it_already_targets_collection():
    client = FakeQdrant("policies__c512_o10")

    set_live_alias(client, "policies__c512_o10")

    assert client.operations == []
