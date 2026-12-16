"""Connector base types and shared helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable


@dataclass
class ConnectorResult:
    records: list[dict] = field(default_factory=list)
    endpoints: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def merge(self, other: "ConnectorResult") -> None:
        self.records.extend(other.records)
        for endpoint in other.endpoints:
            if endpoint not in self.endpoints:
                self.endpoints.append(endpoint)
        self.errors.extend(other.errors)


def safe_parallel(items: list, worker: Callable, *, workers: int = 6) -> tuple[list, list[str]]:
    """Run worker(item) in a thread pool, returning (results, error messages).

    Accepts either (items, worker) or (worker, items) so connectors can keep the
    call site that reads most naturally.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    if callable(items) and not callable(worker):
        items, worker = worker, items
    results: list = [None] * len(items)
    errors: list[str] = []
    if not items:
        return [], []
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(items)))) as pool:
        futures = {pool.submit(worker, item): idx for idx, item in enumerate(items)}
        for future in as_completed(futures):
            idx = futures[future]
            try:
                results[idx] = future.result()
            except Exception as exc:
                results[idx] = None
                errors.append(f"{type(exc).__name__}: {str(exc)[:140]}")
    return results, errors
