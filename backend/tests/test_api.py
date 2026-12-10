import asyncio
import json
import unittest

from backend.app import app, store
from backend.samples import NORMAL_WORKFLOW


class ASGIClient:
    def __init__(self, asgi_app):
        self.app = asgi_app

    async def request(self, method, path, body=None):
        received = []

        async def receive():
            if body is None:
                return {"type": "http.request", "body": b"", "more_body": False}
            payload = json.dumps(body).encode("utf-8")
            return {"type": "http.request", "body": payload, "more_body": False}

        async def send(message):
            received.append(message)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("utf-8"),
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "client": ("127.0.0.1", 12345),
            "server": ("127.0.0.1", 8000),
        }
        await self.app(scope, receive, send)
        status = next(message["status"] for message in received if message["type"] == "http.response.start")
        chunks = b"".join(message.get("body", b"") for message in received if message["type"] == "http.response.body")
        return status, json.loads(chunks) if chunks else None


class APITests(unittest.TestCase):
    def setUp(self):
        self.client = ASGIClient(app)

    def test_health_and_samples(self):
        status, body = asyncio.run(self.client.request("GET", "/api/health"))
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        status, body = asyncio.run(self.client.request("GET", "/api/samples/normal"))
        self.assertEqual(status, 200)
        self.assertEqual(len(body["nodes"]), 5)

    def test_validate_endpoint_rejects_cycle(self):
        cyclic = json.loads(json.dumps(NORMAL_WORKFLOW))
        cyclic["edges"].append({"id": "loop", "source": "overall", "target": "src"})
        status, body = asyncio.run(self.client.request("POST", "/api/workflows/validate", cyclic))
        self.assertEqual(status, 200)
        self.assertFalse(body["valid"])
        self.assertIn("cycle", {issue["code"] for issue in body["issues"]})

    def test_create_run_rejects_invalid_workflow(self):
        status, body = asyncio.run(
            self.client.request("POST", "/api/runs", {"nodes": [], "edges": []})
        )
        self.assertEqual(status, 422)
        self.assertIn("detail", body)

    def test_sse_streams_events_and_finishes(self):
        async def scenario():
            status, body = await self.client.request("POST", "/api/runs", NORMAL_WORKFLOW)
            self.assertEqual(status, 200)
            run_id = body["run_id"]
            context = store.get(run_id)
            deadline = asyncio.get_running_loop().time() + 5
            while context.status not in ("success", "partial", "failed"):
                await asyncio.sleep(0.02)
                if asyncio.get_running_loop().time() > deadline:
                    raise AssertionError("运行未在预期时间内完成")

            chunks = []

            request_seen = False

            async def receive():
                nonlocal request_seen
                if not request_seen:
                    request_seen = True
                    return {"type": "http.request", "body": b"", "more_body": False}
                return {"type": "http.disconnect"}

            async def send(message):
                chunks.append(message)

            scope = {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "GET",
                "scheme": "http",
                "path": "/api/runs/%s/events" % run_id,
                "raw_path": ("/api/runs/%s/events" % run_id).encode("utf-8"),
                "query_string": b"",
                "headers": [],
                "client": ("127.0.0.1", 12345),
                "server": ("127.0.0.1", 8000),
            }
            await app(scope, receive, send)
            stream = b"".join(
                message.get("body", b"") for message in chunks if message["type"] == "http.response.body"
            ).decode("utf-8")
            events = [
                json.loads(line[6:])
                for line in stream.splitlines()
                if line.startswith("data: ")
            ]
            return run_id, events

        run_id, events = asyncio.run(scenario())
        self.assertTrue(events)
        self.assertTrue(all(event["run_id"] == run_id for event in events))
        types = [event["type"] for event in events]
        self.assertIn("run_started", types)
        self.assertIn("node_state", types)
        self.assertIn("node_output", types)
        self.assertEqual(types[-1], "end")
        state_events = [event for event in events if event["type"] == "node_state"]
        states = {event["state"] for event in state_events}
        self.assertIn("running", states)
        self.assertIn("success", states)

    def test_unknown_run_returns_404(self):
        status, _ = asyncio.run(self.client.request("GET", "/api/runs/nope"))
        self.assertEqual(status, 404)
        self.assertEqual(len(store.list_summaries()) > 0, True)


if __name__ == "__main__":
    unittest.main()
