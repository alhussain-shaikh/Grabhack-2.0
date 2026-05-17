import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from .models import AnalysisRun, Candidate, Role, WorkdayApplication
from .seed_data import CANDIDATES, ROLES


def _dump(model) -> str:
    if hasattr(model, "model_dump_json"):
        return model.model_dump_json()
    return model.json()


def _parse(model_cls, payload: str):
    if hasattr(model_cls, "model_validate_json"):
        return model_cls.model_validate_json(payload)
    return model_cls.parse_raw(payload)


class Store:
    def __init__(self, db_path: Path, include_seed_data: bool = True):
        self.db_path = db_path
        self.include_seed_data = include_seed_data
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()
        if self.include_seed_data:
            self.seed_if_needed()

    def _connect(self):
        return sqlite3.connect(str(self.db_path))

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS roles (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS candidates (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_runs (
                    id TEXT PRIMARY KEY,
                    candidate_id TEXT NOT NULL,
                    role_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS applications (
                    id TEXT PRIMARY KEY,
                    role_id TEXT NOT NULL,
                    candidate_id TEXT NOT NULL,
                    analysis_run_id TEXT,
                    payload TEXT NOT NULL,
                    submitted_at TEXT NOT NULL
                )
                """
            )

    def seed_if_needed(self) -> None:
        with self._connect() as conn:
            for role in ROLES:
                conn.execute(
                    "INSERT OR REPLACE INTO roles (id, payload) VALUES (?, ?)",
                    (role.id, _dump(role)),
                )
            now = datetime.utcnow().isoformat()
            for candidate in CANDIDATES:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO candidates (id, payload, source_type, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (candidate.id, _dump(candidate), candidate.source_type, now),
                )

    def list_roles(self) -> List[Role]:
        with self._connect() as conn:
            rows = conn.execute("SELECT id, payload FROM roles").fetchall()
        roles_by_id = {row[0]: _parse(Role, row[1]) for row in rows}
        if not self.include_seed_data:
            roles_by_id = {
                role_id: role
                for role_id, role in roles_by_id.items()
                if role.source_type != "seeded"
            }
        ordered = [roles_by_id[role.id] for role in ROLES if role.id in roles_by_id]
        ordered.extend(role for role_id, role in sorted(roles_by_id.items()) if role_id not in {seed.id for seed in ROLES})
        return ordered

    def get_role(self, role_id: str) -> Optional[Role]:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM roles WHERE id = ?", (role_id,)).fetchone()
        if not row:
            return None
        role = _parse(Role, row[0])
        if not self.include_seed_data and role.source_type == "seeded":
            return None
        return role

    def save_role(self, role: Role) -> Role:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO roles (id, payload) VALUES (?, ?)",
                (role.id, _dump(role)),
            )
        return role

    def list_candidates(self) -> List[Candidate]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload FROM candidates ORDER BY source_type DESC, id ASC"
            ).fetchall()
        candidates = [_parse(Candidate, row[0]) for row in rows]
        if not self.include_seed_data:
            candidates = [candidate for candidate in candidates if candidate.source_type != "seeded"]
        return candidates

    def get_candidate(self, candidate_id: str) -> Optional[Candidate]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM candidates WHERE id = ?", (candidate_id,)
            ).fetchone()
        if not row:
            return None
        candidate = _parse(Candidate, row[0])
        if not self.include_seed_data and candidate.source_type == "seeded":
            return None
        return candidate

    def save_candidate(self, candidate: Candidate) -> Candidate:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO candidates (id, payload, source_type, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    candidate.id,
                    _dump(candidate),
                    candidate.source_type,
                    datetime.utcnow().isoformat(),
                ),
            )
        return candidate

    def delete_candidate(self, candidate_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM candidates WHERE id = ?", (candidate_id,))
            conn.execute("DELETE FROM analysis_runs WHERE candidate_id = ?", (candidate_id,))
            conn.execute("DELETE FROM applications WHERE candidate_id = ?", (candidate_id,))

    def save_analysis(self, run: AnalysisRun) -> AnalysisRun:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO analysis_runs
                (id, candidate_id, role_id, payload, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    run.id,
                    run.candidate_id,
                    run.role_id,
                    _dump(run),
                    run.created_at,
                ),
            )
        return run

    def get_analysis(self, run_id: str) -> Optional[AnalysisRun]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM analysis_runs WHERE id = ?", (run_id,)
            ).fetchone()
        return _parse(AnalysisRun, row[0]) if row else None

    def list_analysis_by_role(self, role_id: str) -> List[AnalysisRun]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload FROM analysis_runs WHERE role_id = ? ORDER BY created_at DESC",
                (role_id,),
            ).fetchall()
        return [_parse(AnalysisRun, row[0]) for row in rows]

    def save_application(self, application: WorkdayApplication) -> WorkdayApplication:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO applications
                (id, role_id, candidate_id, analysis_run_id, payload, submitted_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    application.id,
                    application.role_id,
                    application.candidate_id,
                    application.analysis_run_id,
                    _dump(application),
                    application.submitted_at,
                ),
            )
        return application

    def list_applications(self) -> List[WorkdayApplication]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload FROM applications ORDER BY submitted_at DESC"
            ).fetchall()
        return [_parse(WorkdayApplication, row[0]) for row in rows]

    def list_applications_by_role(self, role_id: str) -> List[WorkdayApplication]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload FROM applications WHERE role_id = ? ORDER BY submitted_at DESC",
                (role_id,),
            ).fetchall()
        return [_parse(WorkdayApplication, row[0]) for row in rows]

    def purge_role_workday_applicants(self, role_id: str) -> dict:
        applications = self.list_applications_by_role(role_id)
        if not applications:
            return {
                "applications_removed": 0,
                "candidates_removed": 0,
                "analyses_removed": 0,
            }

        candidate_ids = {application.candidate_id for application in applications}
        analysis_ids = {
            application.analysis_run_id
            for application in applications
            if application.analysis_run_id
        }

        applications_removed = 0
        candidates_removed = 0
        analyses_removed = 0

        with self._connect() as conn:
            applications_removed = conn.execute(
                "DELETE FROM applications WHERE role_id = ?",
                (role_id,),
            ).rowcount

            for analysis_id in analysis_ids:
                deleted = conn.execute(
                    "DELETE FROM analysis_runs WHERE id = ?",
                    (analysis_id,),
                ).rowcount
                analyses_removed += int(deleted or 0)

            for candidate_id in candidate_ids:
                row = conn.execute(
                    "SELECT payload FROM candidates WHERE id = ?",
                    (candidate_id,),
                ).fetchone()
                if not row:
                    continue
                candidate = _parse(Candidate, row[0])
                if candidate.source_type != "workday":
                    continue

                deleted_candidate = conn.execute(
                    "DELETE FROM candidates WHERE id = ?",
                    (candidate_id,),
                ).rowcount
                candidates_removed += int(deleted_candidate or 0)

                deleted_runs = conn.execute(
                    "DELETE FROM analysis_runs WHERE candidate_id = ? AND role_id = ?",
                    (candidate_id, role_id),
                ).rowcount
                analyses_removed += int(deleted_runs or 0)

        return {
            "applications_removed": int(applications_removed or 0),
            "candidates_removed": candidates_removed,
            "analyses_removed": analyses_removed,
        }

    def clear_for_tests(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM candidates")
            conn.execute("DELETE FROM analysis_runs")
            conn.execute("DELETE FROM applications")
            conn.execute("DELETE FROM roles")
