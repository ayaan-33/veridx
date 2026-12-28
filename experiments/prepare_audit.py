"""Fetch the pinned public dataset only. Do not touch the Orphadata cache."""
import hashlib
import requests
from veridx import config


def prepare():
    cfg = config.experiment_config()
    dest = config.DATASET_PATH
    if dest.exists():
        raw = dest.read_bytes()
    else:
        response = requests.get(cfg["dataset_url"], timeout=90)
        response.raise_for_status()
        raw = response.content
    if hashlib.sha256(raw).hexdigest() != cfg["dataset_sha256"]:
        raise ValueError("Unexpected MAC data. No file written.")
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes(raw)


if __name__ == "__main__":
    prepare()
