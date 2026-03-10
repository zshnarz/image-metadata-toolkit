"""Duplicate and perceptual-similarity grouping."""

from __future__ import annotations

from typing import Any

from .hashing import hamming_distance


def mark_duplicate_groups(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group result entries that share the same SHA-256 hash.

    Each member of a duplicate group is annotated with ``duplicate_group_id``
    and ``duplicate_group_size``.  Returns a list of group summary dicts.
    """
    hash_map: dict[str, list[int]] = {}
    for index, record in enumerate(results):
        file_hash = record.get("sha256")
        if not file_hash or record.get("error"):
            continue
        hash_map.setdefault(str(file_hash), []).append(index)

    groups: list[dict[str, Any]] = []
    group_number = 1
    for file_hash, indexes in hash_map.items():
        if len(indexes) < 2:
            continue
        group_id = f"DUP-{group_number:03d}"
        paths = []
        for index in indexes:
            results[index]["duplicate_group_id"] = group_id
            results[index]["duplicate_group_size"] = len(indexes)
            paths.append(results[index].get("path"))

        groups.append(
            {
                "group_id": group_id,
                "sha256": file_hash,
                "count": len(indexes),
                "paths": paths,
            }
        )
        group_number += 1

    return groups


def mark_similar_groups(
    results: list[dict[str, Any]], similarity_threshold: int
) -> list[dict[str, Any]]:
    """Cluster result entries by perceptual similarity using union-find on dHash
    Hamming distance.

    Pairs whose Hamming distance is at or below *similarity_threshold* are
    merged into the same group.  Each member is annotated with
    ``similar_group_id`` and ``similar_group_size``.
    """
    indexed_hashes: list[tuple[int, str]] = []
    for index, record in enumerate(results):
        record_hash = record.get("perceptual_hash_dhash")
        if not record_hash or record.get("error"):
            continue
        indexed_hashes.append((index, str(record_hash)))

    if len(indexed_hashes) < 2:
        return []

    parent = list(range(len(indexed_hashes)))

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: int, right: int) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    distances: dict[tuple[int, int], int] = {}
    for left in range(len(indexed_hashes)):
        _, left_hash = indexed_hashes[left]
        for right in range(left + 1, len(indexed_hashes)):
            _, right_hash = indexed_hashes[right]
            distance = hamming_distance(left_hash, right_hash)
            distances[(left, right)] = distance
            if distance <= similarity_threshold:
                union(left, right)

    grouped: dict[int, list[int]] = {}
    for node in range(len(indexed_hashes)):
        grouped.setdefault(find(node), []).append(node)

    similar_groups: list[dict[str, Any]] = []
    group_number = 1
    for nodes in grouped.values():
        if len(nodes) < 2:
            continue

        group_id = f"SIM-{group_number:03d}"
        real_indexes = [indexed_hashes[node][0] for node in nodes]

        min_distance: int | None = None
        max_distance: int | None = None
        for left_position in range(len(nodes)):
            for right_position in range(left_position + 1, len(nodes)):
                left = nodes[left_position]
                right = nodes[right_position]
                key = (left, right) if left < right else (right, left)
                distance = distances.get(key)
                if distance is None:
                    continue
                min_distance = distance if min_distance is None else min(min_distance, distance)
                max_distance = distance if max_distance is None else max(max_distance, distance)

        paths: list[str] = []
        for index in real_indexes:
            results[index]["similar_group_id"] = group_id
            results[index]["similar_group_size"] = len(real_indexes)
            paths.append(str(results[index].get("path", "")))

        similar_groups.append(
            {
                "group_id": group_id,
                "count": len(real_indexes),
                "paths": paths,
                "min_hamming_distance": min_distance,
                "max_hamming_distance": max_distance,
            }
        )
        group_number += 1

    return similar_groups
