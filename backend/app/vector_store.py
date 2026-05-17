import hashlib
import math
from pathlib import Path
from typing import Dict, List

from .models import Candidate, HistoricalProfile, Role
from .seed_data import HISTORICAL_PROFILES


def _tokens(text: str) -> List[str]:
    return [
        token.strip(".,:;()[]{}").lower()
        for token in text.split()
        if len(token.strip(".,:;()[]{}")) > 2
    ]


def _hash_embedding(text: str, dims: int = 64) -> List[float]:
    vector = [0.0] * dims
    for token in _tokens(text):
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        index = int(digest[:8], 16) % dims
        vector[index] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def _cosine(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class VectorMemory:
    def __init__(self, persist_path: Path):
        self.persist_path = persist_path
        self.persist_path.mkdir(parents=True, exist_ok=True)
        self.mode = "in-memory-vector"
        self._profiles = HISTORICAL_PROFILES
        self._collection = None
        self._initialize_chroma()

    def _initialize_chroma(self) -> None:
        try:
            import chromadb
            from chromadb.config import Settings

            client = chromadb.PersistentClient(
                path=str(self.persist_path),
                settings=Settings(anonymized_telemetry=False),
            )
            self._collection = client.get_or_create_collection(
                name="mock_historical_success_patterns"
            )
            self._collection.upsert(
                ids=[profile.id for profile in self._profiles],
                documents=[profile.document for profile in self._profiles],
                metadatas=[
                    {
                        "title": profile.title,
                        "patterns": " | ".join(profile.patterns),
                        "outcomes": " | ".join(profile.outcomes),
                    }
                    for profile in self._profiles
                ],
                embeddings=[_hash_embedding(profile.document) for profile in self._profiles],
            )
            self.mode = "chroma-local-vector"
        except Exception:
            self._collection = None
            self.mode = "in-memory-vector"

    def query_similar_profiles(
        self,
        candidate: Candidate,
        role: Role = None,
        top_k: int = 3,
    ) -> List[Dict[str, object]]:
        role_text = ""
        if role is not None:
            role_text = " ".join(
                [
                    role.title,
                    role.department,
                    role.location,
                    role.experience_required,
                    " ".join(role.tech_stack),
                    " ".join(role.responsibilities),
                    " ".join(criterion.description for criterion in role.criteria),
                ]
            )
        query_text = " ".join(
            [
                role_text,
                candidate.current_role,
                " ".join(candidate.skills),
                " ".join(candidate.experience),
                candidate.education,
            ]
        )
        if self._collection is not None:
            try:
                result = self._collection.query(
                    query_embeddings=[_hash_embedding(query_text)],
                    n_results=top_k,
                    include=["metadatas", "documents", "distances"],
                )
                profiles = []
                for index, metadata in enumerate(result.get("metadatas", [[]])[0]):
                    distance = result.get("distances", [[0]])[0][index]
                    profiles.append(
                        {
                            "title": metadata.get("title", "Historical profile"),
                            "patterns": metadata.get("patterns", "").split(" | "),
                            "outcomes": metadata.get("outcomes", "").split(" | "),
                            "score": round(1.0 / (1.0 + float(distance)), 3),
                        }
                    )
                if profiles:
                    return profiles
            except Exception:
                self.mode = "in-memory-vector"

        query_embedding = _hash_embedding(query_text)
        ranked = []
        for profile in self._profiles:
            ranked.append(
                (
                    _cosine(query_embedding, _hash_embedding(profile.document)),
                    profile,
                )
            )
        ranked.sort(reverse=True, key=lambda item: item[0])
        return [
            {
                "title": profile.title,
                "patterns": profile.patterns,
                "outcomes": profile.outcomes,
                "score": round(score, 3),
            }
            for score, profile in ranked[:top_k]
        ]
