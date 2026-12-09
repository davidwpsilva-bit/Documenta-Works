"""Explicit multi-folder boundary, preserving live ancestry checks."""

import hashlib
import json

from .drive import DriveError, FOLDER, VIRTUAL_ROOTS, parse_root


def parse_selection(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 100:
        raise DriveError("invalid_selection")
    roots, keys = set(), {}
    for value in values:
        if not isinstance(value, str):
            raise DriveError("invalid_selection")
        rid, key = parse_root(value)
        if rid in VIRTUAL_ROOTS or rid == "root" or rid.startswith("selection-"):
            raise DriveError("invalid_selection")
        roots.add(rid)
        if key:
            if rid in keys and keys[rid] != key:
                raise DriveError("conflicting_resource_key")
            keys[rid] = key
    return sorted(roots), keys


def selection_id(roots):
    return "selection-" + hashlib.sha256(json.dumps(sorted(set(roots))).encode()).hexdigest()


class SelectedFolders:
    def __init__(self, api, context):
        self.api = api
        self.roots, _ = parse_selection(context["root_ids"])
        self.root_id = selection_id(self.roots)
        if context["root_id"] != self.root_id:
            raise DriveError("invalid_selection")

    @property
    def resource_keys(self):
        return self.api.resource_keys

    @resource_keys.setter
    def resource_keys(self, value):
        self.api.resource_keys = value

    def identity(self):
        return self.api.identity()

    @property
    def supports_changes(self):
        return all(callable(getattr(self.api, name, None))
                   for name in ("start_page_token", "changes"))

    def start_page_token(self, **kwargs):
        return self.api.start_page_token(**kwargs)

    def changes(self, page_token, **kwargs):
        return self.api.changes(page_token, **kwargs)

    def read_document(self, file_id):
        # AuthorizedSearch verifies the selected boundary before and after reading.
        return self.api.read_document(file_id)

    def read_spreadsheet(self, file_id):
        return self.api.read_spreadsheet(file_id)

    def read_presentation(self, file_id):
        return self.api.read_presentation(file_id)

    def read_media(self, file_id):
        return self.api.read_media(file_id)

    def read_csv_page(self, file_id, offset, limit, size):
        return self.api.read_csv_page(file_id, offset, limit, size)

    def search_content(self, terms, page_token=None):
        return self.api.search_content(terms, page_token=page_token)

    def get(self, fid):
        if fid == self.root_id:
            # Losing any selected boundary blocks the aggregate, without leaking names.
            for root in self.roots:
                self.get(root)
            return {"id": fid, "name": f"{len(self.roots)} pastas selecionadas", "mimeType": FOLDER}
        item = self.api.get(fid)
        if fid in self.roots:
            if item.get("trashed") or item.get("mimeType") != FOLDER:
                raise DriveError("root_unavailable")
            return dict(item, parents=[self.root_id])
        return item

    def children(self, parent):
        if parent == self.root_id:
            for root in self.roots:
                yield self.get(root)
        else:
            yield from self.api.children(parent)

    def browse_folders(self, **kwargs):
        return self.api.browse_folders(**kwargs)

    def shared_folders(self, **kwargs):
        return self.api.shared_folders(**kwargs)


def base_api(api):
    return api.api if isinstance(api, SelectedFolders) else api
