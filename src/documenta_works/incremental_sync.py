"""Fail-closed Changes inventory. The published snapshot owns its own cursor.

Baseline work is private and resumable; only fully consumed changes are promoted.
Virtual roots use the explicitly labelled legacy traversal. Shared drives each
have their own feed; the user feed alone cannot establish their completeness.
"""

from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import uuid

from .catalog import is_noise_file
from .drive import DriveError, FOLDER, SHORTCUT, VIRTUAL_ROOTS, validate_change_token
from .folder_scope import base_api, parse_selection, selection_id
from .operation_budget import BudgetExceeded, check_budget, operation_budget
from .paths import atomic_json

KEYS = ('id', 'name', 'mimeType', 'parents', 'createdTime', 'modifiedTime',
        'version', 'webViewLink', 'size')


def supports_changes(api):
    return (getattr(api, 'supports_changes', True)
            and all(callable(getattr(api, name, None))
                    for name in ('start_page_token', 'changes')))


def _id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', value):
        raise DriveError('invalid_metadata')
    return value


class Inventory:
    def __init__(self, api, context, max_folders, max_files, max_changes):
        self.api, self.context = base_api(api), context
        self.max_folders, self.max_files, self.max_changes = max_folders, max_files, max_changes
        self.nodes, self.live, self.reads, self.scanned = {}, {}, 0, 0
        self.change_count, self.page_count = 0, 0
        self.folder_count, self.file_count = 0, 0
        self.by_parent = defaultdict(set)
        self.corpora = {}
        root = context['root_id']
        if root in VIRTUAL_ROOTS:
            raise DriveError('incremental_virtual_root_unsupported')
        self.selection = 'root_ids' in context
        requested = [root]
        if self.selection:
            requested, _ = parse_selection(context['root_ids'])
            if selection_id(requested) != root:
                raise DriveError('invalid_selection')
        self.roots = []
        for rid in requested:
            item = self.get(rid)
            if item.get('trashed') or item['mimeType'] != FOLDER:
                raise DriveError('root_unavailable')
            self.roots.append(item['id'])
            self.corpora[item['id']] = item.get('driveId') or 'user'
        self.roots = sorted(set(self.roots))

    def tick(self):
        check_budget()
        self.reads += 1
        if self.reads > self.max_changes * 65 + self.max_files + self.max_folders * 65:
            raise DriveError('work_limit')

    def clean(self, item):
        if not isinstance(item, dict):
            raise DriveError('invalid_metadata')
        _id(item.get('id'))
        if not isinstance(item.get('name'), str) or not isinstance(item.get('mimeType'), str):
            raise DriveError('invalid_metadata')
        if item.get('driveId'):
            _id(item['driveId'])
        parents = item.get('parents', [])
        if not isinstance(parents, list) or len(parents) > 1:
            raise DriveError('ambiguous_ancestry')
        for parent in parents:
            _id(parent)
        return {key: deepcopy(item.get(key)) for key in KEYS} | {'parents': parents,
                                                                 'trashed': bool(item.get('trashed')),
                                                                 'driveId': item.get('driveId')}

    def get(self, fid):
        self.tick()
        if fid not in self.live:
            item = self.clean(self.api.get(fid))
            if fid != 'root' and item['id'] != fid:
                raise DriveError('invalid_metadata')
            self.live[fid] = item
            self.live[item['id']] = item
        return self.live[fid]

    def chain(self, item):
        """Only live reads can prove ancestry; stored nodes never authorize scope."""
        chain, seen = [], set()
        for _ in range(65):
            self.tick()
            fid = item['id']
            if fid in seen:
                raise DriveError('ancestry_cycle')
            seen.add(fid)
            if item.get('trashed'):
                return None
            chain.append(item)
            if fid in self.roots:
                return list(reversed(chain))
            parents = item['parents']
            if not parents:
                return None
            try:
                item = self.get(parents[0])
            except DriveError as error:
                if str(error) in {'not_found', 'access_denied'}:
                    return None
                raise
            if item['mimeType'] != FOLDER:
                raise DriveError('invalid_ancestor')
        raise DriveError('depth_limit')

    def put(self, item):
        chain = self.chain(item)
        if chain is None:
            return False
        for node in chain:
            self.store(node)
        self.check_size()
        return True

    def store(self, node):
        fid = node['id']
        old = self.nodes.get(fid)
        if old:
            self.folder_count -= old['mimeType'] == FOLDER
            self.file_count -= old['mimeType'] != FOLDER
            for parent in old['parents']:
                self.by_parent[parent].discard(fid)
        self.nodes[fid] = node
        self.folder_count += node['mimeType'] == FOLDER
        self.file_count += node['mimeType'] != FOLDER
        for parent in node['parents']:
            self.by_parent[parent].add(fid)

    def load(self, nodes):
        if not isinstance(nodes, dict):
            raise DriveError('invalid_inventory_graph')
        for fid, raw in nodes.items():
            self.tick()
            node = self.clean(raw)
            if fid != node['id']:
                raise DriveError('invalid_inventory_graph')
            self.store(node)
        self.check_size()

    def check_size(self):
        if self.folder_count > self.max_folders or self.file_count > self.max_files:
            raise DriveError('inventory_limit')

    def prune(self, fid):
        # Stored edges identify records to discard, never grant access. A
        # separately selected nested root remains an independent boundary.
        pending, removed = [fid], set()
        while pending:
            current = pending.pop()
            self.tick()
            if current in removed:
                continue
            removed.add(current)
            pending.extend(child for child in self.by_parent.get(current, ())
                           if child not in self.roots)
        for key in removed:
            old = self.nodes.pop(key, None)
            if old:
                self.folder_count -= old['mimeType'] == FOLDER
                self.file_count -= old['mimeType'] != FOLDER
                for parent in old['parents']:
                    self.by_parent[parent].discard(key)
            self.by_parent.pop(key, None)
        return removed

    def scan(self, pending, done=None, save=lambda pending, done: None):
        done = set(done or ())
        while pending:
            self.tick()
            fid = pending[0]
            if fid in done:
                raise DriveError('folder_cycle')
            self.scanned += 1
            if self.scanned > self.max_folders:
                raise DriveError('folder_limit')
            discovered = []
            unavailable = False
            try:
                folder = self.get(fid)
                if (folder['trashed'] or folder['mimeType'] != FOLDER
                        or not self.put(folder)):
                    if fid in self.roots:
                        raise DriveError('root_unavailable')
                    unavailable = True
                else:
                    for raw in self.api.children(fid):
                        self.tick()
                        item = self.clean(raw)
                        if item['trashed']:
                            continue
                        if item['parents'] != [fid]:
                            raise DriveError('unverified_parent')
                        if not self.put(item):
                            raise DriveError('outside_scope')
                        if item['mimeType'] == FOLDER:
                            if item['id'] == fid:
                                raise DriveError('folder_cycle')
                            if (item['id'] not in done and item['id'] not in pending
                                    and item['id'] not in discovered):
                                discovered.append(item['id'])
            except DriveError as error:
                if fid in self.roots or str(error) not in {'not_found', 'access_denied'}:
                    raise
                unavailable = True
            if unavailable:
                # Baseline queues are historical hints. Definitive disappearance
                # must not prevent reaching Changes replay on every retry.
                # Transient failures and selected roots remain fail-closed.
                removed = self.prune(fid)
                pending[:] = [queued for queued in pending if queued == fid or queued not in removed]
                discovered = []
            done.add(fid)
            pending[:] = pending[1:] + discovered
            save(pending, done)

    def consume(self, token, progress, max_pages, corpus="user"):
        self.live.clear()
        seen, changed = set(), {}
        for page_number in range(max_pages):
            self.tick()
            validate_change_token(token)
            if token in seen:
                raise DriveError('pagination_cycle')
            seen.add(token)
            self.page_count += 1
            if self.page_count > max_pages:
                raise DriveError('page_limit')
            page = (self.api.changes(token) if corpus == 'user'
                    else self.api.changes(token, drive_id=corpus))
            if not isinstance(page, dict) or not isinstance(page.get('changes'), list):
                raise DriveError('invalid_changes')
            for change in page['changes']:
                self.tick()
                self.change_count += 1
                if self.change_count > self.max_changes:
                    raise DriveError('change_limit')
                if not isinstance(change, dict):
                    raise DriveError('invalid_changes')
                if change.get('changeType', 'file') == 'drive':
                    # Drive membership events in the user log are unrelated to
                    # My Drive scope; selected shared drives use separate logs
                    # and their root access is checked before promotion.
                    continue
                if change.get('changeType', 'file') != 'file':
                    raise DriveError('invalid_changes')
                fid = _id(change.get('fileId'))
                if not isinstance(change.get('removed', False), bool):
                    raise DriveError('invalid_changes')
                changed[fid] = change.get('removed', False)
                if len(changed) > self.max_changes:
                    raise DriveError('change_limit')
            progress(dict(mode='incremental', phase='checking_changes', pages=page_number + 1,
                          files=len(self.nodes), folders=0))
            following, final = page.get('nextPageToken'), page.get('newStartPageToken')
            if bool(following) == bool(final):
                raise DriveError('invalid_changes')
            validate_change_token(following or final)
            if final:
                break
            token = following
        else:
            raise DriveError('page_limit')
        # Fresh metadata, not a historical change payload, decides membership.
        for fid, removed in changed.items():
            self.tick()
            if fid in self.roots:
                if removed:
                    raise DriveError('root_unavailable')
                # A root rename does not require reading all its descendants.
                item = self.get(fid)
                if item['trashed'] or item['mimeType'] != FOLDER:
                    raise DriveError('root_unavailable')
                self.store(item)
                continue
            self.prune(fid)
            # A corpus tombstone can describe a move while access remains.
            # Re-read before deciding to discard; never let feed order lose it.
            try:
                item = self.get(fid)
            except DriveError as error:
                if str(error) in {'not_found', 'access_denied'}:
                    continue
                raise
            if not self.put(item):
                continue
            if item['mimeType'] == FOLDER:
                self.scan([fid])
        return final

    def snapshot(self, token):
        files = []
        for node in self.nodes.values():
            self.tick()
            if node['mimeType'] in {FOLDER, SHORTCUT} or is_noise_file(node):
                continue
            chain, current, seen = [], node, set()
            for _ in range(65):
                fid = current['id']
                if fid in seen:
                    raise DriveError('ancestry_cycle')
                seen.add(fid)
                if fid in self.roots:
                    if self.selection:
                        chain.append(current)
                    break
                if current is not node:
                    chain.append(current)
                parents = current['parents']
                if len(parents) != 1 or parents[0] not in self.nodes:
                    raise DriveError('invalid_inventory_graph')
                current = self.nodes[parents[0]]
            else:
                raise DriveError('depth_limit')
            chain.reverse()
            client = {'id': chain[0]['id'], 'name': chain[0]['name']} if chain else None
            files.append({key: node.get(key) for key in KEYS} | {
                'path': [n['name'] for n in chain], 'clientFolder': client,
                'rootId': self.context['root_id']})
        return dict(schemaVersion=1, collectionId=uuid.uuid4().hex,
                    collectedAt=datetime.now(timezone.utc).isoformat(),
                    accountId=self.context['account_id'], rootId=self.context['root_id'],
                    complete=True, folders=sum(n['mimeType'] == FOLDER for n in self.nodes.values()),
                    files=files, shortcuts=sum(n['mimeType'] == SHORTCUT for n in self.nodes.values()),
                    pendingFolders=0, errors=[],
                    scope='Raiz selecionada e subpastas; metadados apenas, atalhos não seguidos.',
                    driveChanges=dict(version=1, tokens=token, roots=self.roots,
                                      corpora=self.corpora, nodes=self.nodes))


def incremental_inventory(api, context, data_dir, progress=lambda value: None,
                          max_folders=10000, max_files=40000, deadline_seconds=900,
                          max_changes=50000, max_pages=1000, baseline=False, reset_baseline=False):
    directory = Path(data_dir)
    latest, work = directory / 'inventory_latest.json', directory / 'incremental-baseline.json'
    mode = 'incremental'
    if reset_baseline:
        baseline = True
    try:
        with operation_budget(deadline_seconds):
            if api.identity() != context['account_id']:
                raise DriveError('account_mismatch')
            inv = Inventory(api, context, max_folders, max_files, max_changes)
            old = json.loads(latest.read_text(encoding='utf-8')) if latest.exists() else None
            if old is not None and not isinstance(old, dict):
                raise DriveError('invalid_inventory')
            if old and (old.get('accountId') != context['account_id']
                        or old.get('rootId') != context['root_id']):
                raise DriveError('inventory_context_mismatch')
            cursor = old.get('driveChanges') if old else None
            if cursor is not None and not isinstance(cursor, dict):
                raise DriveError('invalid_inventory')
            if cursor and not baseline:
                if (not old.get('complete') or cursor.get('version') != 1
                        or cursor.get('roots') != inv.roots
                        or cursor.get('corpora') != inv.corpora):
                    raise DriveError('changes_baseline_required')
                inv.load(cursor['nodes'])
                token = cursor['tokens']
            else:
                mode = 'baseline'
                if reset_baseline:
                    try:
                        work.unlink(missing_ok=True)
                    except OSError:
                        pass
                state = json.loads(work.read_text(encoding='utf-8')) if (not reset_baseline and work.exists()) else None
                if state is not None and not isinstance(state, dict):
                    raise DriveError('invalid_baseline')
                if state:
                    if (state.get('accountId') != context['account_id']
                            or state.get('rootId') != context['root_id']
                            or state.get('roots') != inv.roots
                            or state.get('corpora') != inv.corpora):
                        raise DriveError('baseline_context_mismatch')
                    token = state['tokens']
                    inv.load(state['nodes'])
                    pending, done = state['pending'], state['done']
                else:
                    # Persist BEFORE the first folder page; retries keep this exact token.
                    token = {corpus: (api.start_page_token() if corpus == 'user'
                                      else api.start_page_token(drive_id=corpus))
                             for corpus in sorted(set(inv.corpora.values()))}
                    pending, done = list(inv.roots), []
                if (not isinstance(token, dict)
                        or set(token) != set(inv.corpora.values())
                        or not isinstance(pending, list) or not isinstance(done, (list, set))):
                    raise DriveError('invalid_baseline')
                for fid in list(pending) + list(done):
                    _id(fid)
                for value in token.values():
                    validate_change_token(value)

                def save(pending, done):
                    atomic_json(work, dict(accountId=context['account_id'], rootId=context['root_id'],
                                          roots=inv.roots, corpora=inv.corpora, tokens=token, nodes=inv.nodes,
                                          pending=pending, done=sorted(done)))
                    progress(dict(mode='baseline', phase='reading_folders', folders=len(done),
                                  files=sum(n['mimeType'] != FOLDER for n in inv.nodes.values()),
                                  pending=len(pending)))
                save(pending, done)
                inv.scan(pending, done, save)
            if not isinstance(token, dict) or set(token) != set(inv.corpora.values()):
                raise DriveError('invalid_change_token')
            token = {corpus: inv.consume(value, progress, max_pages, corpus)
                     for corpus, value in token.items()}
            snapshot = inv.snapshot(token)
            # Identity and boundaries must still hold immediately before promotion.
            if api.identity() != context['account_id']:
                raise DriveError('account_mismatch')
            inv.live.clear()
            for fid in inv.roots:
                root = inv.get(fid)
                if (root['trashed'] or root['mimeType'] != FOLDER
                        or (root.get('driveId') or 'user') != inv.corpora[fid]):
                    raise DriveError('root_unavailable')
            check_budget()
            atomic_json(directory / 'candidate.json', snapshot)
            atomic_json(latest, snapshot)
            # A leftover baseline is harmless after promotion; latest owns the cursor.
            try:
                work.unlink(missing_ok=True)
            except OSError:
                pass
            return dict(status='complete', mode=mode, files=len(snapshot['files']),
                        folders=snapshot['folders'], resumed=bool(mode == 'baseline' and state),
                        pending_folders=0, candidate_path=str(directory / 'candidate.json'))
    except (DriveError, BudgetExceeded, OSError, ValueError, KeyError, TypeError) as error:
        reason = str(error) if isinstance(error, DriveError) else 'incremental_unavailable'
        return dict(status='failed', mode=mode, files=0, folders=0, reason=reason,
                    preserved_inventory=True)
