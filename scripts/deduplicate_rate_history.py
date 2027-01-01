"""Audit historical keys without changing committed observations.

Keep the legacy command name for existing daily jobs. LocalJsonlStore
already filters new writes. Same-day key collisions can represent repricing.
"""
from pathlib import Path

from services.deduplication import observation_natural_key
from storage.local_jsonl import iter_jsonl_records, jsonl_partition_paths


SOURCE = Path("data/rates")


def main() -> None:
    shards = jsonl_partition_paths(SOURCE)
    if not shards:
        print(f"No rate history found at {SOURCE}")
        return
    total = collisions = 0
    for shard in shards:
        keys = set()
        count = 0
        for row in iter_jsonl_records(shard):
            keys.add(observation_natural_key(row))
            count += 1
        repeated = count - len(keys)
        if repeated:
            print(f"{shard}: {repeated} repeated natural keys, all observations retained")
        total += count
        collisions += repeated
    print(f"Audited {len(shards)} rate shards: {total} observations, {collisions} within-shard repeats")


if __name__ == "__main__":
    main()
