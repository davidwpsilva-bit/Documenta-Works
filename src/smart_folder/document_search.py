"""Compatibility adapter for the pilot portal; portable core lives in documenta_works."""

from pathlib import Path
from documenta_works.catalog import DocumentIndex as _DocumentIndex
from documenta_works.catalog import normalize as normalize, phrase_in as phrase_in, TOPICS as TOPICS

DATA = Path(__file__).with_name("panel_data")


class DocumentIndex(_DocumentIndex):
    def __init__(self, data_dir: Path = DATA):
        super().__init__(data_dir)
