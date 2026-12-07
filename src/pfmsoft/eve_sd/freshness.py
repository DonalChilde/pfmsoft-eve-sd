"""Compare release manifests without reading schemas or records."""

from pfmsoft.eve_sd.models import DatasetFreshness, FreshnessReport, ReleaseManifest


def compare_manifests(
    local: ReleaseManifest | None, target: ReleaseManifest
) -> FreshnessReport:
    """Compare local and target release dataset membership and versions."""
    local_tables = {} if local is None else local.tables
    names = sorted(local_tables.keys() | target.tables.keys())
    datasets: list[DatasetFreshness] = []
    for name in names:
        local_table = local_tables.get(name)
        target_table = target.tables.get(name)
        if local_table is None:
            status = "added"
        elif target_table is None:
            status = "removed"
        elif local_table.version == target_table.version:
            status = "unchanged"
        else:
            status = "changed"
        datasets.append(
            DatasetFreshness(
                dataset=name,
                status=status,
                local_version=None if local_table is None else local_table.version,
                target_version=None if target_table is None else target_table.version,
            )
        )
    return FreshnessReport(
        local_release_id=None if local is None else local.release_id,
        local_build_number=None if local is None else local.build_number,
        target_release_id=target.release_id,
        target_build_number=target.build_number,
        is_empty=local is None,
        datasets=tuple(datasets),
    )
