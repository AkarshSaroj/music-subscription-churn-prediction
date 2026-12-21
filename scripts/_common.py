"""Shared paths and the DuckDB connection used by the pipeline scripts."""

import time
from contextlib import contextmanager
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW_V2 = RAW / "data" / "churn_comp_refresh"  # where the Kaggle archive puts the _v2 files
PROCESSED = ROOT / "data" / "processed"
DB_PATH = ROOT / "data" / "kkbox.duckdb"
FIGURES = ROOT / "outputs" / "figures"


def load_config():
    with open(ROOT / "config" / "assumptions.yaml") as f:
        return yaml.safe_load(f)


def raw_file(name):
    """Find a raw CSV in data/raw or the churn_comp_refresh subfolder."""
    for folder in (RAW, RAW_V2):
        if (folder / name).exists():
            return (folder / name).as_posix()
    raise FileNotFoundError(f"{name} not found under {RAW}")


def connect(read_only=False):
    """DuckDB connection with the memory limits from config (Mac has 16 GB RAM)."""
    cfg = load_config()["duckdb"]
    tmp = ROOT / cfg["temp_directory"]
    tmp.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(DB_PATH.as_posix(), read_only=read_only)
    con.execute(f"SET memory_limit='{cfg['memory_limit']}'")
    con.execute(f"SET threads={int(cfg['threads'])}")
    con.execute(f"SET temp_directory='{tmp.as_posix()}'")
    con.execute("SET preserve_insertion_order=false")  # lets large writes stream with less memory
    return con


@contextmanager
def timed(label):
    start = time.time()
    print(f"-> {label} ...", flush=True)
    yield
    print(f"   done in {time.time() - start:,.1f}s", flush=True)
