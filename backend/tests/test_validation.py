import unittest

from backend.models import Workflow
from backend.validation import validate_workflow


def _node(node_id, node_type, **params):
    return {
        "id": node_id,
        "type": node_type,
        "label": node_id,
        "position": {"x": 0, "y": 0},
        "params": params if params else {},
    }


def _edge(edge_id, source, target):
    return {"id": edge_id, "source": source, "target": target}


def _workflow(nodes, edges):
    return Workflow.model_validate({"nodes": nodes, "edges": edges})


class ValidationTests(unittest.TestCase):
    def _codes(self, workflow):
        return {issue.code for issue in validate_workflow(workflow).issues}

    def test_valid_dag_passes(self):
        workflow = _workflow(
            [
                _node("in", "input", data=[{"a": 1}]),
                _node("tf", "transform", assignments=[{"target": "b", "expression": "a + 1"}]),
                _node("fl", "filter", expression="b > 1"),
                _node("ag", "aggregate", operations=[{"op": "count"}]),
            ],
            [_edge("e1", "in", "tf"), _edge("e2", "tf", "fl"), _edge("e3", "fl", "ag")],
        )
        result = validate_workflow(workflow)
        self.assertTrue(result.valid, result.issues)

    def test_self_loop_rejected(self):
        workflow = _workflow(
            [_node("in", "input", data=[]), _node("ag", "aggregate", operations=[{"op": "count"}])],
            [_edge("e", "ag", "ag")],
        )
        self.assertIn("self_loop", self._codes(workflow))

    def test_duplicate_edge_rejected(self):
        workflow = _workflow(
            [_node("in", "input", data=[]), _node("ag", "aggregate", operations=[{"op": "count"}])],
            [_edge("e1", "in", "ag"), _edge("e2", "in", "ag")],
        )
        self.assertIn("duplicate_edge", self._codes(workflow))

    def test_cycle_rejected(self):
        workflow = _workflow(
            [
                _node("in", "input", data=[{"a": 1}]),
                _node("tf", "transform", assignments=[{"target": "b", "expression": "a"}]),
                _node("fl", "filter", expression="b"),
            ],
            [_edge("e1", "in", "tf"), _edge("e2", "tf", "fl"), _edge("e3", "fl", "tf")],
        )
        self.assertIn("cycle", self._codes(workflow))

    def test_missing_upstream_and_multiple_inputs(self):
        workflow = _workflow(
            [
                _node("a", "input", data=[{"v": 1}]),
                _node("b", "input", data=[{"v": 2}]),
                _node("tf", "transform", assignments=[{"target": "w", "expression": "v"}]),
            ],
            [_edge("e1", "a", "tf"), _edge("e2", "b", "tf")],
        )
        codes = self._codes(workflow)
        self.assertIn("multiple_inputs", codes)

    def test_bad_expression_rejected(self):
        workflow = _workflow(
            [
                _node("in", "input", data=[{"a": 1}]),
                _node("tf", "transform", assignments=[{"target": "b", "expression": "a.__class__"}]),
            ],
            [_edge("e", "in", "tf")],
        )
        self.assertIn("bad_expression", self._codes(workflow))

    def test_empty_graph_rejected(self):
        workflow = _workflow([], [])
        result = validate_workflow(workflow)
        self.assertFalse(result.valid)
        self.assertEqual(result.issues[0].code, "empty_graph")


if __name__ == "__main__":
    unittest.main()
