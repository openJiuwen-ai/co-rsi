# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Attempt tree reconstructed from committed archive facts, including failed proposals."""

import copy
import json

from corsi.kernel.execution.supervisor import decode
from corsi.substrate.storage._archive_storage import read_regular


class CandidateTree:
    """A read-only projection; the archive remains the persistence authority.

    Nodes identify attempts, not content hashes: identical candidates, failures
    and no-change attempts must remain distinct search observations.
    """

    def __init__(self, archive, *, events=None):
        self.events = list(events) if events is not None else [
            r["event"] for r in archive.history()
            if r["event"].get("metadata", {}).get("invocation") != "manual"]
        self.nodes = {}
        roots = [e["snapshot"]["snapshot_id"] for e in self.events
                 if e["kind"] == "snapshot_recorded" and "attempt_id" not in e]
        self.root_id = roots[0] if roots else None
        self.nodes["root"] = dict(node_id="root", attempt_id=None, parent_node_id=None,
            parent_snapshot_id=None, snapshot_id=self.root_id, status="root",
            evaluations=[], record_ids=[], artifacts=[], stages={}, call_schema_version=1, calls=[])
        self.inherited_tree_nodes = set()
        for event in self.events:
            # The inherited nodes keep evaluations attached to their original attempts.
            if (self.inherited_tree_nodes and event["kind"] == "evaluation_recorded"
                    and event.get("metadata", {}).get("imported_from")):
                continue
            if event["kind"] == "checkpoint_imported" and event.get("artifacts"):
                tree = event["metadata"].get("method") == "tree_exploration"
                path = event["artifacts"][0]["path"]
                for node in json.loads(read_regular(archive.directory, path)):
                    if tree:
                        self.inherited_tree_nodes.add(node["node_id"])
                    elif node["node_id"] == "root":
                        continue
                    self.nodes[node["node_id"]] = dict(
                        node, record_ids=[], artifacts=[], stages={}, calls=[], call_schema_version=1
                    )
            attempt = event.get("attempt_id")
            if attempt is None and event["kind"] == "runtime_recorded":
                key = event.get("metadata", {}).get("key", "")
                attempt = key.split(":", 1)[0] if key.startswith("attempt-") else None
            if attempt is None:
                if event["kind"] == "version_promoted":
                    for node in self.nodes.values():
                        if node["snapshot_id"] == event["snapshot"]["snapshot_id"]:
                            node["promoted"] = True
                            break
                if event["kind"] == "evaluation_recorded" and event["snapshot"]["snapshot_id"] == self.root_id:
                    self._evaluation(self.nodes["root"], event)
                continue
            node = self.nodes.setdefault(attempt, dict(node_id=attempt, attempt_id=attempt,
                parent_node_id=None, parent_snapshot_id=None, snapshot_id=None,
                status="running", evaluations=[], record_ids=[], artifacts=[], stages={}, call_schema_version=1, calls=[]))
            if event.get("metadata", {}).get("evolution_round") is not None:
                node["evolution_round"] = event["metadata"]["evolution_round"]
            if event.get("metadata", {}).get("control"):
                node["control"] = True
            node["record_ids"].append(event["record_id"])
            node["artifacts"].extend(event.get("artifacts", []))
            if (event["kind"] == "runtime_recorded"
                    and event.get("metadata", {}).get("key") == f"{attempt}:batch"):
                ref = event["artifacts"][0]
                node.update(json.loads(read_regular(archive.directory, ref["path"])))
            if event["kind"] == "attempt_started":
                if "parent" in event:
                    node["parent_snapshot_id"] = event["parent"]["snapshot_id"]
                if "round" in event.get("metadata", {}):
                    node["round"] = event["metadata"]["round"]
            if (
                event["kind"] == "runtime_recorded"
                and event.get("metadata", {}).get("key") == f"{attempt}:parent"
            ):
                ref = event["artifacts"][0]
                node["parent_snapshot_id"] = json.loads(read_regular(archive.directory, ref["path"]))["snapshot_id"]
            if event["kind"] == "stage_result":
                metadata = event.get("metadata", {})
                role = metadata.get("role", event["stage"])
                node["stages"][role] = event["record_id"]
                step_id = metadata.get("step_id", event["record_id"].removesuffix(":stage-result").removesuffix(":stage-failure"))
                call = next((item for item in node["calls"] if item["step_id"] == step_id), None)
                if call is None:
                    call = dict(step_id=step_id)
                    node["calls"].append(call)
                call.update(stage=event["stage"], role=role, status=event["status"],
                            record_id=event["record_id"], artifacts=event.get("artifacts", []))
                if event["status"] == "completed" and event["stage"] in ("select", "diagnose", "optimize"):
                    ref = event["artifacts"][0]
                    fact = json.loads(read_regular(archive.directory, ref["path"]))
                    value = decode(fact["value"])
                    if event["stage"] == "select":
                        if hasattr(value, "parent_ids"):
                            node["selected_parents"] = list(value.parent_ids)
                            call["selected_parents"] = list(value.parent_ids)
                        else:
                            node["parent_snapshot_id"] = value.parent_id
                            call["parent_snapshot_id"] = value.parent_id
                    elif event["stage"] == "diagnose":
                        node["direction"] = value.summary[:4000]
                    else:
                        node["snapshot_id"] = value["snapshot_id"]
                        call["snapshot_id"] = value["snapshot_id"]
            if event["kind"] == "attempt_finished":
                node.update(status=event["status"], reason=event["reason"])
                node["parent_snapshot_id"] = event.get("parent", {}).get("snapshot_id", node["parent_snapshot_id"])
                node["snapshot_id"] = event.get("candidate", {}).get("snapshot_id", node["snapshot_id"])
            if event["kind"] == "evaluation_recorded":
                self._evaluation(node, event)
        producers = {self.root_id: "root"} if self.root_id else {}
        for node in self.nodes.values():
            if node["snapshot_id"] is not None:
                producers.setdefault(node["snapshot_id"], node["node_id"])
        for node in self.nodes.values():
            parent = node["parent_snapshot_id"]
            if parent is not None:
                node["parent_node_id"] = producers.get(parent)

    @staticmethod
    def _evaluation(node, event):
        if event["purpose"] not in ("train", "val"):
            return
        node["evaluations"].append(dict(evaluation_id=event["evaluation_id"],
            snapshot_id=event["snapshot"]["snapshot_id"], purpose=event["purpose"],
            complete=event.get("metadata", {}).get("complete", False),
            metrics=event.get("metrics", {}), conditions=event.get("conditions")))

    def resolve(self, anchor):
        if anchor in self.nodes:
            return anchor
        matches = [n["node_id"] for n in self.nodes.values() if n["snapshot_id"] == anchor]
        if not matches:
            raise ValueError("Unknown candidate anchor")
        return matches[0]  # deterministic first-producing attempt for snapshot aliases

    def committed_nodes(self):
        """Preserve the original order of observations that may guide future selection."""
        committed = {e.get("metadata", {}).get("key", "").removeprefix("evolution-round:").removesuffix(":commit")
                     for e in self.events if e["kind"] == "runtime_recorded"
                     and e.get("metadata", {}).get("key", "").startswith("evolution-round:")
                     and e["metadata"]["key"].endswith(":commit")}
        return [
            node for node in self.nodes.values()
            if not node.get("control") and (
                not node.get("evolution_round") or node["evolution_round"] in committed
                or node["node_id"] in self.inherited_tree_nodes
            )
        ]

    def summary(self, *, primary_metric=None, eligible_ids=(), committed_only=True):
        """Project public search evidence for selection, with pending rounds opt-in."""
        nodes = self.committed_nodes() if committed_only else [
            node for node in self.nodes.values() if not node.get("control")
        ]
        children = {n["node_id"]: [] for n in nodes}
        for node in nodes:
            if node["parent_node_id"] in children:
                children[node["parent_node_id"]].append(node)
        by_id = {n["node_id"]: n for n in nodes}
        scores = {}
        for node in nodes:
            valid = [e for e in node["evaluations"] if e["snapshot_id"] == node["snapshot_id"]
                     and e["purpose"] == "val" and e["complete"]]
            scores[node["node_id"]] = valid[-1]["metrics"].get(primary_metric) if valid else None
        result = []
        for node in nodes:
            cursor, seen = node, set()
            while cursor.get("parent_node_id") in by_id:
                if cursor["node_id"] in seen:
                    raise ValueError("Candidate ancestry contains a cycle")
                seen.add(cursor["node_id"])
                cursor = by_id[cursor["parent_node_id"]]
            relatives = children[node["node_id"]]
            score = scores[node["node_id"]]
            parent_score = scores.get(node["parent_node_id"])
            result.append(dict(node_id=node["node_id"], snapshot_id=node["snapshot_id"],
                parent_snapshot_id=node["parent_snapshot_id"], parent_node_id=node["parent_node_id"],
                status=node["status"], eligible=node["snapshot_id"] in eligible_ids,
                direction=node.get("direction"), selection_reason=node.get("selection_reason"),
                evolution_round=node.get("evolution_round"), slot=node.get("slot"),
                depth=len(seen), children_count=len(relatives), visits=len(relatives),
                failed_children=sum(n["status"] in ("failed", "rejected_filter") for n in relatives),
                score=score, improvement=(score-parent_score if type(score) in (int,float)
                    and type(parent_score) in (int,float) else None),
                evaluations=[{k:e[k] for k in ("evaluation_id","snapshot_id","purpose","complete","metrics")}
                             for e in node["evaluations"]]))
        import hashlib
        revision = hashlib.sha256(json.dumps(result,sort_keys=True,allow_nan=False).encode()).hexdigest()
        return dict(schema_version=1, revision=revision, root_snapshot_id=self.root_id,
                    primary_metric=primary_metric, nodes=result)

    def query(self, *, scope="all", anchor=None, status=None):
        """Return chronological nodes; ancestors excludes anchor, siblings includes it."""
        if scope not in ("all", "ancestors", "successful", "parent_and_siblings"):
            raise ValueError("Unknown candidate scope")
        selected = list(self.nodes)
        if scope in ("ancestors", "parent_and_siblings"):
            if anchor is None:
                raise ValueError("This candidate scope requires an anchor")
            key = self.resolve(anchor)
            parent = self.nodes[key]["parent_node_id"]
            if scope == "ancestors":
                selected = []
                while parent is not None:
                    selected.append(parent)
                    parent = self.nodes[parent]["parent_node_id"]
            else:
                selected = [k for k, n in self.nodes.items()
                            if k == key or (parent is not None and n["parent_node_id"] == parent)]
        if scope == "successful":
            selected = [k for k in selected if k != "root" and
                        (self.nodes[k]["status"] == "promoted" or self.nodes[k].get("promoted", False))]
        keys = set(selected)
        return copy.deepcopy([n for k, n in self.nodes.items()
                              if k in keys and (status is None or n["status"] == status)])

