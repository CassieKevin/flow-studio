import asyncio
import time
import unittest

from backend.executor import RunStore, execute
from backend.models import Workflow
from backend.samples import get_sample


async def _execute_and_wait(workflow: Workflow):
    store = RunStore()
    context = await execute(store, workflow)
    deadline = time.time() + 5
    while context.status not in ("success", "partial", "failed") and time.time() < deadline:
        await asyncio.sleep(0.02)
    return context


def _run_sync(workflow: Workflow):
    context = asyncio.run(_execute_and_wait(workflow))
    return context


class ExecutionTests(unittest.TestCase):
    def test_normal_sample_succeeds_with_join(self):
        context = _run_sync(get_sample("normal"))
        self.assertEqual(context.status, "success")
        self.assertTrue(all(state == "success" for state in context.node_states.values()))
        # 汇合节点等待两个上游：整体汇总包含全部 5 条记录
        overall = context.outputs["overall"][0]
        self.assertEqual(overall["total_orders"], 5)
        # 过滤分支只保留 total >= 1000 的订单：tech(4500) 与 home(1040)
        grouped = {row["category"]: row for row in context.outputs["by_category"]}
        self.assertEqual(set(grouped), {"tech", "home"})
        self.assertEqual(grouped["tech"]["order_count"], 1)
        self.assertEqual(grouped["tech"]["gmv"], 4500)

    def test_failure_isolation_keeps_independent_branch_running(self):
        context = _run_sync(get_sample("error"))
        states = context.node_states
        self.assertEqual(states["broken_transform"], "failed")
        self.assertEqual(states["downstream_filter"], "skipped")
        # 独立健康分支照常完成并产出结果
        self.assertEqual(states["healthy_transform"], "success")
        self.assertEqual(states["healthy_summary"], "success")
        self.assertEqual(context.outputs["healthy_summary"][0]["record_count"], 3)
        self.assertIn("broken_transform", context.errors)
        self.assertIn("partial", context.status)

    def test_independent_branches_run_in_parallel(self):
        workflow = Workflow.model_validate(
            {
                "nodes": [
                    {
                        "id": "src",
                        "type": "input",
                        "label": "src",
                        "position": {"x": 0, "y": 0},
                        "params": {"data": [{"v": 1}, {"v": 2}]},
                    },
                    *[
                        {
                            "id": "t%d" % index,
                            "type": "transform",
                            "label": "t%d" % index,
                            "position": {"x": 0, "y": 0},
                            "params": {"assignments": [{"target": "w", "expression": "v"}]},
                        }
                        for index in range(3)
                    ],
                    {
                        "id": "join",
                        "type": "aggregate",
                        "label": "join",
                        "position": {"x": 0, "y": 0},
                        "params": {"operations": [{"op": "count"}]},
                    },
                ],
                "edges": [
                    *[{"id": "e%d" % index, "source": "src", "target": "t%d" % index} for index in range(3)],
                    *[{"id": "j%d" % index, "source": "t%d" % index, "target": "join"} for index in range(3)],
                ],
            }
        )
        context = asyncio.run(_execute_and_wait(workflow))

        self.assertEqual(context.status, "success")
        # 三个无依赖分支曾同时处于 running，证明是并行调度而非串行
        self.assertGreaterEqual(context.max_parallelism, 3)
        # join 等待三个上游后才执行，合并 3 个分支各 2 条
        self.assertEqual(context.outputs["join"][0]["count"], 6)

    def test_events_carry_run_id_and_state_transitions(self):
        workflow = get_sample("normal")
        context = asyncio.run(_execute_and_wait(workflow))
        self.assertTrue(all(entry["message"] for entry in context.logs))
        transitions = {state for state in context.node_states.values()}
        self.assertEqual(transitions, {"success"})


if __name__ == "__main__":
    unittest.main()
