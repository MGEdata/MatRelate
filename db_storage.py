"""
Database Storage Module
Use SQLite to store extraction results
"""

import sqlite3
import json
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path


class DatabaseManager:
    """Database Manager"""

    def __init__(self, db_path: str = "extraction_results.db"):
        """
        Initialize database manager

        Args:
            db_path: Database file path
        """
        self.db_path = db_path
        self._init_database()

    def _init_database(self):
        """Initialize database table structure"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS extraction_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_name TEXT,
                input_file TEXT,
                status TEXT,
                created_at TEXT,
                completed_at TEXT,
                error_message TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                doi TEXT,
                title TEXT,
                abstract_en TEXT,
                abstract_zh TEXT,
                keywords TEXT,
                language TEXT,
                source_file TEXT,
                metadata_json TEXT,
                created_at TEXT,
                updated_at TEXT,
                FOREIGN KEY (task_id) REFERENCES extraction_tasks(id)
            )
        """)
        cursor.execute("PRAGMA table_info(papers)")
        paper_columns = [row[1] for row in cursor.fetchall()]
        for column in (
            "task_id", "doi", "title", "abstract_en", "abstract_zh",
            "keywords", "language", "source_file", "metadata_json",
            "created_at", "updated_at",
        ):
            if column not in paper_columns:
                cursor.execute(f"ALTER TABLE papers ADD COLUMN {_quote_identifier(column)} TEXT")

        # Skeleton: matches SkeletonItemHash
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS skeleton (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                specimen_id TEXT,
                base_material TEXT,
                filler_material TEXT,
                welding_method TEXT,
                data_features TEXT,
                source_quote TEXT,
                FOREIGN KEY (task_id) REFERENCES extraction_tasks(id)
            )
        """)

        cursor.execute("PRAGMA table_info(skeleton)")
        skeleton_columns = [row[1] for row in cursor.fetchall()]

        if 'specimen_id' not in skeleton_columns:
            cursor.execute("ALTER TABLE skeleton ADD COLUMN specimen_id TEXT")
        if 'data_features' not in skeleton_columns:
            cursor.execute("ALTER TABLE skeleton ADD COLUMN data_features TEXT")
        if 'source_quote' not in skeleton_columns:
            cursor.execute("ALTER TABLE skeleton ADD COLUMN source_quote TEXT")

        # MaterialDimension: matches MaterialDimensionItemHash
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS material_dimension (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                specimen_id TEXT,
                grade TEXT,
                material_type TEXT,
                composition_unit TEXT,
                chemical_composition TEXT,
                material_size TEXT,
                tensile_strength_name TEXT,
                tensile_strength_value TEXT,
                tensile_strength_unit TEXT,
                yield_strength_name TEXT,
                yield_strength_value TEXT,
                yield_strength_unit TEXT,
                elongation_name TEXT,
                elongation_value TEXT,
                elongation_unit TEXT,
                FOREIGN KEY (task_id) REFERENCES extraction_tasks(id)
            )
        """)

        cursor.execute("PRAGMA table_info(material_dimension)")
        material_columns = [row[1] for row in cursor.fetchall()]
        if 'specimen_id' not in material_columns:
            cursor.execute("ALTER TABLE material_dimension ADD COLUMN specimen_id TEXT")
        if 'material_size' not in material_columns:
            cursor.execute("ALTER TABLE material_dimension ADD COLUMN material_size TEXT")
        if 'composition_unit' not in material_columns:
            cursor.execute("ALTER TABLE material_dimension ADD COLUMN composition_unit TEXT")

        # SampleFacts: matches SampleFactItemHash
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sample_facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                specimen_id TEXT,
                test_method TEXT,
                welding_params TEXT,
                testing_area TEXT,
                testing_standard TEXT,
                testing_specimen_size TEXT,
                hardness_name TEXT,
                hardness_value TEXT,
                hardness_unit TEXT,
                stretching_rate_name TEXT,
                stretching_rate_value TEXT,
                stretching_rate_unit TEXT,
                tensile_strength_name TEXT,
                tensile_strength_value TEXT,
                tensile_strength_unit TEXT,
                yield_strength_name TEXT,
                yield_strength_value TEXT,
                yield_strength_unit TEXT,
                elongation_name TEXT,
                elongation_value TEXT,
                elongation_unit TEXT,
                reduction_of_area_name TEXT,
                reduction_of_area_value TEXT,
                reduction_of_area_unit TEXT,
                Charpy_notch_shape TEXT,
                Charpy_impact_test_temperature_name TEXT,
                Charpy_impact_test_temperature_value TEXT,
                Charpy_impact_test_temperature_unit TEXT,
                impact_energy_name TEXT,
                impact_energy_value TEXT,
                impact_energy_unit TEXT,
                COTD_name TEXT,
                COTD_value TEXT,
                COTD_unit TEXT,
                FOREIGN KEY (task_id) REFERENCES extraction_tasks(id)
            )
        """)

        cursor.execute("PRAGMA table_info(sample_facts)")
        sample_columns = [row[1] for row in cursor.fetchall()]
        if 'specimen_id' not in sample_columns:
            cursor.execute("ALTER TABLE sample_facts ADD COLUMN specimen_id TEXT")
        if 'test_method' not in sample_columns:
            cursor.execute("ALTER TABLE sample_facts ADD COLUMN test_method TEXT")
        if 'welding_params' not in sample_columns:
            cursor.execute("ALTER TABLE sample_facts ADD COLUMN welding_params TEXT")
        if 'testing_area' not in sample_columns:
            cursor.execute("ALTER TABLE sample_facts ADD COLUMN testing_area TEXT")
        if 'testing_standard' not in sample_columns:
            cursor.execute("ALTER TABLE sample_facts ADD COLUMN testing_standard TEXT")
        if 'testing_specimen_size' not in sample_columns:
            cursor.execute("ALTER TABLE sample_facts ADD COLUMN testing_specimen_size TEXT")

        # DeepResults: matches DeepNestedResultItem
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS deep_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                specimen_id TEXT,
                data_features TEXT,
                welding_method TEXT,
                base_material TEXT,
                filler_material TEXT,
                welding_params TEXT,
                test_method TEXT,
                testing_area TEXT,
                testing_standard TEXT,
                testing_specimen_size TEXT,
                hardness_name TEXT,
                hardness_value TEXT,
                hardness_unit TEXT,
                stretching_rate_name TEXT,
                stretching_rate_value TEXT,
                stretching_rate_unit TEXT,
                tensile_strength_name TEXT,
                tensile_strength_value TEXT,
                tensile_strength_unit TEXT,
                yield_strength_name TEXT,
                yield_strength_value TEXT,
                yield_strength_unit TEXT,
                elongation_name TEXT,
                elongation_value TEXT,
                elongation_unit TEXT,
                reduction_of_area_name TEXT,
                reduction_of_area_value TEXT,
                reduction_of_area_unit TEXT,
                Charpy_notch_shape TEXT,
                Charpy_impact_test_temperature_name TEXT,
                Charpy_impact_test_temperature_value TEXT,
                Charpy_impact_test_temperature_unit TEXT,
                impact_energy_name TEXT,
                impact_energy_value TEXT,
                impact_energy_unit TEXT,
                COTD_name TEXT,
                COTD_value TEXT,
                COTD_unit TEXT,
                validation_passed INTEGER,
                validation_errors TEXT,
                FOREIGN KEY (task_id) REFERENCES extraction_tasks(id)
            )
        """)

        cursor.execute("PRAGMA table_info(deep_results)")
        deep_columns = [row[1] for row in cursor.fetchall()]
        if 'test_method' not in deep_columns:
            cursor.execute("ALTER TABLE deep_results ADD COLUMN test_method TEXT")
        if 'testing_area' not in deep_columns:
            cursor.execute("ALTER TABLE deep_results ADD COLUMN testing_area TEXT")
        if 'testing_standard' not in deep_columns:
            cursor.execute("ALTER TABLE deep_results ADD COLUMN testing_standard TEXT")
        if 'testing_specimen_size' not in deep_columns:
            cursor.execute("ALTER TABLE deep_results ADD COLUMN testing_specimen_size TEXT")

        conn.commit()
        conn.close()

    def create_task(self, task_name: str, input_file: str, paper_metadata: Optional[Dict[str, Any]] = None) -> int:
        """
        Create new extraction task

        Args:
            task_name: Task name
            input_file: Input file path
            paper_metadata: Optional DOI/title/abstract metadata for the paper

        Returns:
            Task ID
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO extraction_tasks (task_name, input_file, status, created_at)
            VALUES (?, ?, ?, ?)
        """, (task_name, input_file, "running", datetime.now().isoformat()))

        task_id = cursor.lastrowid
        conn.commit()
        conn.close()

        if paper_metadata:
            metadata = dict(paper_metadata)
            metadata.setdefault("title", task_name)
            metadata.setdefault("source_file", input_file)
            known_keys = {
                "doi", "title", "abstract_en", "abstract_zh",
                "keywords", "language", "source_file", "metadata",
            }
            paper_kwargs = {key: metadata.pop(key) for key in list(metadata.keys()) if key in known_keys}
            extra_metadata = paper_kwargs.pop("metadata", {}) or {}
            if not isinstance(extra_metadata, dict):
                extra_metadata = {"metadata": extra_metadata}
            if metadata:
                extra_metadata = {**extra_metadata, **metadata}
            self.upsert_paper(task_id=task_id, metadata=extra_metadata, **paper_kwargs)

        return task_id

    def upsert_paper(
        self,
        task_id: Optional[int] = None,
        doi: str = "",
        title: str = "",
        abstract_en: str = "",
        abstract_zh: str = "",
        keywords: Any = "",
        language: str = "",
        source_file: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Insert or update paper metadata used by cross-paper GraphRAG."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        now = datetime.now().isoformat()
        doi_norm = str(doi or "").strip()
        title_norm = str(title or "").strip()
        source_norm = str(source_file or "").strip()
        keyword_text = _normalize_db_value(keywords) or ""
        metadata_json = json.dumps(metadata or {}, ensure_ascii=False)

        existing_id = None
        if task_id is not None:
            cursor.execute("SELECT id FROM papers WHERE task_id = ? LIMIT 1", (task_id,))
            row = cursor.fetchone()
            existing_id = row[0] if row else None
        if existing_id is None and doi_norm:
            cursor.execute("SELECT id FROM papers WHERE doi = ? LIMIT 1", (doi_norm,))
            row = cursor.fetchone()
            existing_id = row[0] if row else None
        if existing_id is None and title_norm:
            cursor.execute("SELECT id FROM papers WHERE title = ? LIMIT 1", (title_norm,))
            row = cursor.fetchone()
            existing_id = row[0] if row else None

        values = (
            task_id,
            doi_norm,
            title_norm,
            str(abstract_en or "").strip(),
            str(abstract_zh or "").strip(),
            keyword_text,
            str(language or "").strip(),
            source_norm,
            metadata_json,
            now,
        )

        if existing_id is None:
            cursor.execute("""
                INSERT INTO papers (
                    task_id, doi, title, abstract_en, abstract_zh, keywords,
                    language, source_file, metadata_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, values + (now,))
            paper_id = cursor.lastrowid
        else:
            cursor.execute("""
                UPDATE papers
                SET task_id = COALESCE(?, task_id),
                    doi = COALESCE(NULLIF(?, ''), doi),
                    title = COALESCE(NULLIF(?, ''), title),
                    abstract_en = COALESCE(NULLIF(?, ''), abstract_en),
                    abstract_zh = COALESCE(NULLIF(?, ''), abstract_zh),
                    keywords = COALESCE(NULLIF(?, ''), keywords),
                    language = COALESCE(NULLIF(?, ''), language),
                    source_file = COALESCE(NULLIF(?, ''), source_file),
                    metadata_json = ?,
                    updated_at = ?
                WHERE id = ?
            """, values + (existing_id,))
            paper_id = existing_id

        conn.commit()
        conn.close()
        return paper_id

    def update_task_status(self, task_id: int, status: str, error_message: str = None):
        """Update task status"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if status in ["completed", "failed"]:
            completed_at = datetime.now().isoformat()
            cursor.execute("""
                UPDATE extraction_tasks
                SET status = ?, completed_at = ?, error_message = ?
                WHERE id = ?
            """, (status, completed_at, error_message, task_id))
        else:
            cursor.execute("""
                UPDATE extraction_tasks
                SET status = ?
                WHERE id = ?
            """, (status, task_id))

        conn.commit()
        conn.close()

    def save_skeleton(self, task_id: int, skeleton_items: list):
        """Save skeleton table data - SkeletonItemHash"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for item in skeleton_items:
            base_material = getattr(item, 'base_material', [])
            base_material_json = _to_json(base_material) if base_material else ''

            filler_mat_list = getattr(item, 'filler_material', [])
            filler_mat_json = _serialize_list_of_models(filler_mat_list)

            source_quote = getattr(item, 'source_quote', [])
            source_quote_json = _to_json(source_quote) if source_quote else ''

            cursor.execute("""
                INSERT INTO skeleton (task_id, specimen_id, base_material, filler_material,
                    welding_method, data_features, source_quote)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                task_id,
                getattr(item, 'specimen_id', ''),
                base_material_json,
                filler_mat_json,
                getattr(item, 'welding_method', ''),
                getattr(item, 'data_features', ''),
                source_quote_json
            ))

        conn.commit()
        conn.close()

    def save_material_dimension(self, task_id: int, materials: list):
        """Save material dimension data - MaterialDimensionItemHash"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for item in materials:
            data = _object_to_record(item)
            data["task_id"] = task_id
            if "chemical_composition" in data:
                data["chemical_composition"] = _serialize_dict(data.get("chemical_composition"))
            self._insert_dynamic(cursor, "material_dimension", data)

        conn.commit()
        conn.close()

    def save_sample_facts(self, task_id: int, samples: list):
        """Save sample fact data - SampleFactItemHash"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for item in samples:
            data = _object_to_record(item)
            data["task_id"] = task_id
            if "welding_params" in data:
                data["welding_params"] = _serialize_list_of_models(data.get("welding_params"))
            self._insert_dynamic(cursor, "sample_facts", data)

        conn.commit()
        conn.close()

    def save_deep_results(self, task_id: int, deep_results: list, validation_passed: bool = True, errors: list = None):
        """Save deep results data - DeepNestedResultItem"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for item in deep_results:
            data = _object_to_record(item)
            data["task_id"] = task_id
            for field in ("base_material", "filler_material", "welding_params"):
                if field in data:
                    data[field] = _to_json(data[field])
            data["validation_passed"] = 1 if validation_passed else 0
            data["validation_errors"] = json.dumps(errors, ensure_ascii=False) if errors else "[]"
            self._insert_dynamic(cursor, "deep_results", data)

        conn.commit()
        conn.close()

    def _insert_dynamic(self, cursor, table_name: str, data: Dict[str, Any]):
        """Insert a row and add missing columns for dynamic user_goal fields."""
        record = {
            key: _normalize_db_value(value)
            for key, value in data.items()
            if key != "id"
        }
        if not record:
            return

        self._ensure_columns(cursor, table_name, record)

        columns = list(record.keys())
        placeholders = ", ".join(["?"] * len(columns))
        quoted_columns = ", ".join(_quote_identifier(column) for column in columns)
        sql = f"INSERT INTO {_quote_identifier(table_name)} ({quoted_columns}) VALUES ({placeholders})"
        cursor.execute(sql, [record[column] for column in columns])

    def _ensure_columns(self, cursor, table_name: str, data: Dict[str, Any]):
        """Ensure SQLite table has columns for all keys in data."""
        quoted_table = _quote_identifier(table_name)
        cursor.execute(f"PRAGMA table_info({quoted_table})")
        existing_columns = {row[1] for row in cursor.fetchall()}

        for column in data.keys():
            if column in existing_columns or column == "id":
                continue
            cursor.execute(
                f"ALTER TABLE {quoted_table} ADD COLUMN {_quote_identifier(column)} TEXT"
            )
            existing_columns.add(column)

    def get_task_summary(self, task_id: int) -> Dict[str, Any]:
        """Get task summary"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT task_name, input_file, status, created_at, completed_at FROM extraction_tasks WHERE id = ?", (task_id,))
        task = cursor.fetchone()

        cursor.execute("SELECT COUNT(*) FROM skeleton WHERE task_id = ?", (task_id,))
        skeleton_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM material_dimension WHERE task_id = ?", (task_id,))
        material_dim_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM sample_facts WHERE task_id = ?", (task_id,))
        sample_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM deep_results WHERE task_id = ?", (task_id,))
        deep_count = cursor.fetchone()[0]

        conn.close()

        return {
            "task_id": task_id,
            "task_name": task[0] if task else None,
            "input_file": task[1] if task else None,
            "status": task[2] if task else None,
            "created_at": task[3] if task else None,
            "completed_at": task[4] if task else None,
            "skeleton_count": skeleton_count,
            "material_dimension_count": material_dim_count,
            "sample_count": sample_count,
            "deep_result_count": deep_count
        }


# ==================== Helper Functions ====================

def _quote_identifier(identifier: str) -> str:
    """Quote SQLite identifiers while preserving dynamic column names."""
    return '"' + str(identifier).replace('"', '""') + '"'


def _object_to_record(obj: Any) -> Dict[str, Any]:
    """Convert dict/Pydantic/simple objects to a flat record dict."""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return dict(obj)
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if hasattr(obj, "__dict__"):
        return {
            key: value
            for key, value in vars(obj).items()
            if not key.startswith("_")
        }
    return {}


def _normalize_db_value(value: Any) -> Any:
    """Normalize dynamic values for SQLite storage."""
    if value is None:
        return None
    if isinstance(value, (str, int, float, bytes)):
        return value
    if isinstance(value, bool):
        return 1 if value else 0
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    if isinstance(value, (dict, list, tuple)):
        try:
            return json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            return str(value)
    return str(value)


def _to_json(value: Any) -> str:
    """Serialize a value to JSON string, handling Pydantic models."""
    if value is None:
        return ''
    if hasattr(value, 'model_dump'):
        value = value.model_dump()
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


def _serialize_list_of_models(items: Any) -> str:
    """Serialize a list of dicts/models to JSON string."""
    if not items:
        return '[]'
    if isinstance(items, str):
        return items
    serialized = []
    for it in items:
        if hasattr(it, 'model_dump'):
            serialized.append(it.model_dump())
        elif isinstance(it, dict):
            serialized.append(it)
        elif hasattr(it, '__dict__'):
            serialized.append(it.__dict__)
        else:
            serialized.append(str(it))
    try:
        return json.dumps(serialized, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(serialized)


def _serialize_dict(value: Any) -> Optional[str]:
    """Serialize a dict (or dict-like) to JSON string."""
    if value is None or value == {} or value == '':
        return None
    if hasattr(value, 'model_dump'):
        value = value.model_dump()
    if isinstance(value, dict):
        try:
            return json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            return str(value)
    return str(value)


_db_instance = None


def get_database(db_path: str = "extraction_results.db") -> DatabaseManager:
    """Get database instance (singleton)"""
    global _db_instance
    if _db_instance is None:
        _db_instance = DatabaseManager(db_path)
    return _db_instance
