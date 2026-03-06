"""Base source configuration."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SourceConfig:
    """Configuration for a single data source."""

    name: str
    description: str
    url: str
    table_name: str
    file_glob: str  # glob pattern to find the data file inside extracted ZIP
    delimiter: str = "\t"
    has_header: bool = True
    indexes: list[str] = field(default_factory=list)
    # DuckDB read_csv options beyond the basics
    csv_options: dict = field(default_factory=dict)
