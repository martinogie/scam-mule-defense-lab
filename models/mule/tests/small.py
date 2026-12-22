"""The small run's settings, shared by the mule tests."""

from dataclasses import replace

from scamsim.config import load_config

SMALL = replace(load_config("dev"), customers=3_000, businesses=150, months=2)
