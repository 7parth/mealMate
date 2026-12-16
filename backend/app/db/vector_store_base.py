"""Storage-agnostic abstract interface for exemplar vector stores."""

from __future__ import annotations

from abc import ABC, abstractmethod


class VectorStoreBase(ABC):
    """Abstract vector store interface so SemanticRouter never depends on Neon directly."""

    @abstractmethod
    def add_exemplar(
        self,
        text: str,
        intent: str,
        language: str,
        embedding: list[float],
    ) -> None:
        ...

    @abstractmethod
    def search_similar(
        self,
        embedding: list[float],
        k: int = 5,
        language: str | None = None,
    ) -> list[dict]:
        ...

    @abstractmethod
    def get_exemplar_by_id(self, exemplar_id: int) -> dict | None:
        ...

    @abstractmethod
    def count(self) -> int:
        ...
