"""Download docs from HuggingFace and organize into data/.

Uses page_id for servicenow-docs, breadcrumbs+filename for gitlab-docs,
and breadcrumbs for erpnext-docs to build directory hierarchy.
For servicenow-docs, deduplicates across releases, keeping the latest version.

Usage:
    pip install datasets
    python download_docs.py servicenow-docs
    python download_docs.py gitlab-docs
    python download_docs.py erpnext-docs
"""

import argparse
import hashlib
from pathlib import Path
from urllib.parse import urlparse

from datasets import load_dataset

DOCS_DIR = Path(__file__).resolve().parent.parent / "data"

DATASETS = {
    "servicenow-docs": "ServiceNow-AI/servicenow-docs",
    "gitlab-docs": "ServiceNow-AI/gitlab-docs",
    "erpnext-docs": "ServiceNow-AI/erpnext-docs",
}

# ServiceNow release ordering (higher index = newer)
RELEASE_ORDER = {
    "": 0,
    "sandiego": 1,
    "tokyo": 2,
    "utah": 3,
    "vancouver": 4,
    "washingtondc": 5,
    "xanadu": 6,
    "yokohama": 7,
    "zurich": 8,
}

MAX_NAME_BYTES = 245  # macOS limit is 255; leave room for ".md" + safety margin


def safe_name(name: str) -> str:
    """Normalize and truncate a single path component."""
    # Standardize dashes to underscores
    name = name.replace("-", "_")
    if len(name.encode()) <= MAX_NAME_BYTES:
        return name
    stem, _, ext = name.rpartition(".")
    suffix = hashlib.md5(name.encode()).hexdigest()[:8]
    # Truncate stem, keep extension
    max_stem = MAX_NAME_BYTES - len(ext.encode()) - 1 - 9  # 1 for dot, 9 for _hash
    truncated = stem.encode()[:max_stem].decode(errors="ignore")
    return f"{truncated}_{suffix}.{ext}"


def page_id_to_path(page_id: str) -> Path:
    """Convert a page_id like 'a/b/c/page.html' to Path('a/b/c/page.md')."""
    if page_id.endswith(".html"):
        page_id = page_id[:-5] + ".md"
    elif not page_id.endswith(".md"):
        page_id = page_id + ".md"
    parts = Path(page_id).parts
    safe_parts = [safe_name(p) for p in parts]
    return Path(*safe_parts)


def url_to_path(url: str) -> Path:
    """Convert a URL to a relative file path."""
    parsed = urlparse(url)
    # Use the path portion, strip leading slash
    path = parsed.path.lstrip("/")
    if not path:
        path = "index"
    return page_id_to_path(path)


def breadcrumbs_to_path(breadcrumbs: list[str], filename: str) -> Path:
    """Convert breadcrumbs hierarchy + filename to a relative file path."""
    parts = list(breadcrumbs) + [filename]
    safe_parts = [safe_name(p) for p in parts]
    return Path(*safe_parts)


def get_page_path(row: dict, dataset_name: str) -> str:
    """Extract the page identifier from a row based on dataset type."""
    if dataset_name == "servicenow-docs":
        return row["page_id"]
    elif dataset_name == "gitlab-docs":
        # Use breadcrumbs (hierarchy) + filename as the canonical path
        return "/".join(row["breadcrumbs"] + [row["filename"]])
    elif dataset_name == "erpnext-docs":
        # breadcrumbs[:-1] is hierarchy, breadcrumbs[-1] is the page name
        return "/".join(row["breadcrumbs"])
    raise ValueError(f"Unknown dataset: {dataset_name}")


def dedup_servicenow(ds) -> dict[str, int]:
    """Deduplicate servicenow-docs by release, keeping the latest version."""
    best: dict[str, tuple[int, int]] = {}  # page_id -> (release_rank, row_index)

    for idx, row in enumerate(ds):
        pid = row["page_id"]
        rank = RELEASE_ORDER.get(row["release"] or "", 0)
        if pid not in best or rank > best[pid][0]:
            best[pid] = (rank, idx)

    return {pid: idx for pid, (_, idx) in best.items()}


def dedup_by_page_path(ds, dataset_name: str) -> dict[str, int]:
    """Simple dedup: keep the last occurrence for each page path."""
    best: dict[str, int] = {}
    for idx, row in enumerate(ds):
        pid = get_page_path(row, dataset_name)
        if pid in best:
            print(pid)
        best[pid] = idx

    return best


def main():
    parser = argparse.ArgumentParser(description="Download docs from HuggingFace.")
    parser.add_argument(
        "dataset",
        choices=list(DATASETS.keys()),
        help="Which dataset to download.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory (default: data/<dataset-name>).",
    )
    args = parser.parse_args()

    dataset_name = args.dataset
    hf_name = DATASETS[dataset_name]
    output_dir = args.output_dir or DOCS_DIR / dataset_name

    print(f"Loading dataset {hf_name}...")
    ds = load_dataset(hf_name, split="train")
    print(f"Loaded {len(ds)} rows.")

    # Deduplicate
    if dataset_name == "servicenow-docs":
        best = dedup_servicenow(ds)
    else:
        best = dedup_by_page_path(ds, dataset_name)

    print(f"Unique pages after dedup: {len(best)}")

    # Write files
    written = 0
    for pid, idx in best.items():
        row = ds[idx]
        content = row["rich_text"] or ""
        if not content.strip():
            continue

        if dataset_name == "servicenow-docs":
            rel_path = page_id_to_path(pid)
        elif dataset_name == "gitlab-docs":
            rel_path = breadcrumbs_to_path(row["breadcrumbs"], row["filename"])
        elif dataset_name == "erpnext-docs":
            bc = row["breadcrumbs"]
            rel_path = breadcrumbs_to_path(bc[:-1], bc[-1] + ".md")
        else:
            rel_path = url_to_path(pid)

        out = output_dir / rel_path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content)
        written += 1

        if written % 5000 == 0:
            print(f"  Written {written} files...")

    print(f"Done. Wrote {written} files to {output_dir}")


if __name__ == "__main__":
    main()
