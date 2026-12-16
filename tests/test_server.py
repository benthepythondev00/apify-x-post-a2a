import http.server
import json
import pathlib
import sys
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import generate_card  # noqa: E402
import server  # noqa: E402

SLOW_ID = "999999999999999999"
FAIL_ID = "888888888888888888"

FIXTURE_ROWS = [
    {
        "type": "tweet",
        "id": "2109320622882873464",
        "url": "https://x.com/NASA/status/2109320622882873464",
        "text": "Artemis launch update https://t.co/example",
        "lang": "en",
        "createdAt": "2026-10-10T07:48:10Z",
        "likeCount": 100,
        "retweetCount": 10,
        "replyCount": 5,
        "quoteCount": 2,
        "bookmarkCount": 3,
        "viewCount": 1000,
        "hashtags": ["Space"],
        "mentions": ["esa"],
        "urls": ["https://nasa.gov/artemis"],
        "media": [{"type": "photo", "url": "https://pbs.twimg.com/media/1.jpg", "videoUrl": None, "altText": "rocket"}],
        "isQuote": False,
        "quotedPostId": None,
        "isRepost": False,
        "repostedPostId": None,
        "possiblySensitive": False,
        "editedVersions": 0,
        "author": {
            "id": "11348282",
            "userName": "NASA",
            "name": "NASA",
            "followers": 1000000,
            "isBlueVerified": True,
            "profilePicture": "https://pbs.twimg.com/profile_images/1.jpg",
        },
        "input": "2109320622882873464",
        "scrapedAt": "2026-12-16T00:00:00+00:00",
    },
    {
        "type": "tweet",
        "id": "20",
        "url": "https://x.com/jack/status/20",
        "text": "just setting up my twttr",
        "lang": "en",
        "createdAt": "2026-03-21T20:50:14Z",
        "likeCount": 50,
        "retweetCount": 20,
        "replyCount": 1,
        "quoteCount": 0,
        "bookmarkCount": 1,
        "viewCount": 500,
        "hashtags": ["hello", "world"],
        "mentions": [],
        "urls": [],
        "media": [{"type": "video", "url": "https://pbs.twimg.com/thumb.jpg", "videoUrl": "https://video.twimg.com/v.mp4", "altText": None}],
        "isQuote": False,
        "quotedPostId": None,
        "isRepost": False,
        "repostedPostId": None,
        "possiblySensitive": False,
        "editedVersions": 1,
        "author": {
            "id": "12",
            "userName": "jack",
            "name": "jack",
            "followers": 5000,
            "isBlueVerified": False,
            "profilePicture": None,
        },
        "input": "20",
        "scrapedAt": "2026-12-16T00:00:00+00:00",
    },
    {
        "type": "tweet",
        "id": "2108826911359050211",
        "url": "https://x.com/SpaceX/status/2108826911359050211",
        "text": "Falcon 9 lands again",
        "lang": "es",
        "createdAt": "2026-11-01T12:00:00Z",
        "likeCount": 30,
        "retweetCount": 4,
        "replyCount": 2,
        "quoteCount": 1,
        "bookmarkCount": 0,
        "viewCount": 300,
        "hashtags": ["Space", "Falcon9"],
        "mentions": [],
        "urls": [],
        "media": [
            {"type": "video", "url": "https://pbs.twimg.com/t2.jpg", "videoUrl": "https://video.twimg.com/v2.mp4", "altText": None},
            {"type": "photo", "url": "https://pbs.twimg.com/p2.jpg", "videoUrl": None, "altText": None},
        ],
        "isQuote": True,
        "quotedPostId": "123",
        "isRepost": True,
        "repostedPostId": "456",
        "possiblySensitive": False,
        "editedVersions": 0,
        "author": {
            "id": "34743251",
            "userName": "SpaceX",
            "name": "SpaceX",
            "followers": 40000000,
            "isBlueVerified": True,
            "profilePicture": None,
        },
        "input": "2108826911359050211",
        "scrapedAt": "2026-12-16T00:00:00+00:00",
    },
    {
        "type": "tweet",
        "id": "2100000000000000000",
        "url": "https://x.com/NASA/status/2100000000000000000",
        "text": "No engagement data yet",
        "lang": None,
        "createdAt": None,
        "likeCount": None,
        "retweetCount": None,
        "replyCount": None,
        "quoteCount": None,
        "bookmarkCount": None,
        "viewCount": None,
        "hashtags": [],
        "mentions": [],
        "urls": [],
        "media": [],
        "isQuote": False,
        "quotedPostId": None,
        "isRepost": False,
        "repostedPostId": None,
        "possiblySensitive": False,
        "editedVersions": 0,
        "author": {
            "id": "11348282",
            "userName": "NASA",
            "name": "NASA",
            "followers": 1000000,
            "isBlueVerified": True,
            "profilePicture": None,
        },
        "input": "2100000000000000000",
        "scrapedAt": "2026-12-16T00:00:00+00:00",
    },
]


class MockApify(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address):
        super().__init__(address, MockApifyHandler)
        self.lock = threading.Lock()
        self.actor_inputs = []
        self.runs = {}
        self.aborts = []
        self.counter = 0
        self.token = "test-token"


class MockApifyHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        return query.get("token", [""])[0] == self.server.token

    def _mode(self, body):
        entries = body.get("postUrls") or []
        if FAIL_ID in entries:
            return "fail"
        if SLOW_ID in entries:
            return "slow"
        return "ok"

    def do_POST(self):
        if not self._authorized():
            return self._send(401, {"error": {"type": "unauthorized"}})
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        if path == "/v2/acts/benthepythondev~x-post-scraper/runs":
            with self.server.lock:
                self.server.counter += 1
                run_id = f"run-{self.server.counter}"
                dataset_id = f"ds-{self.server.counter}"
                mode = self._mode(body)
                status = "FAILED" if mode == "fail" else "RUNNING"
                run = {
                    "id": run_id,
                    "status": status,
                    "defaultDatasetId": dataset_id,
                    "statusMessage": "Simulated actor failure" if status == "FAILED" else "",
                    "mode": mode,
                }
                self.server.runs[run_id] = run
                self.server.actor_inputs.append(body)
            return self._send(200, {"data": run})
        if path.startswith("/v2/actor-runs/") and path.endswith("/abort"):
            run_id = path.split("/")[3]
            with self.server.lock:
                run = self.server.runs.get(run_id)
                if run:
                    run["status"] = "ABORTED"
                self.server.aborts.append(run_id)
            return self._send(200, {"data": run or {}})
        return self._send(404, {"error": {"type": "record-not-found"}})

    def do_GET(self):
        if not self._authorized():
            return self._send(401, {"error": {"type": "unauthorized"}})
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/v2/actor-runs/"):
            run_id = path.split("/")[3]
            with self.server.lock:
                run = self.server.runs.get(run_id)
                if not run:
                    return self._send(404, {"error": {"type": "record-not-found"}})
                if run["status"] == "RUNNING" and run.get("mode") != "slow":
                    run["status"] = "SUCCEEDED"
                payload = dict(run)
            return self._send(200, {"data": payload})
        if path.startswith("/v2/datasets/") and path.endswith("/items"):
            return self._send(200, FIXTURE_ROWS)
        return self._send(404, {"error": {"type": "record-not-found"}})


def request(url, method="GET", payload=None, headers=None, raw=None):
    data = None
    request_headers = {"X-IE-Probe": "1"}
    if raw is not None:
        data = raw.encode("utf-8") if isinstance(raw, str) else raw
        request_headers["Content-Type"] = "application/json"
    elif payload is not None:
        data = json.dumps(payload).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    if headers:
        request_headers.update(headers)
    req = urllib.request.Request(url, data=data, method=method, headers=request_headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


class A2AServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock = MockApify(("127.0.0.1", 0))
        cls.mock_url = f"http://127.0.0.1:{cls.mock.server_address[1]}"
        cls.mock_thread = threading.Thread(target=cls.mock.serve_forever, daemon=True)
        cls.mock_thread.start()
        client = server.ApifyClient(
            token="test-token",
            base_url=cls.mock_url,
            actor="benthepythondev~x-post-scraper",
            timeout=5,
            poll_interval=0.01,
        )
        cls.httpd = server.create_server(
            "127.0.0.1", 0, client=client, public_url="", bearer_token=""
        )
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.mock.shutdown()
        cls.mock.server_close()

    def rpc(self, method, params=None, headers=None, request_id=1):
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        status, resp_headers, body = request(self.base + "/a2a", "POST", payload, headers)
        self.assertEqual(status, 200)
        return json.loads(body.decode("utf-8"))

    def search_message(self, data=None, text=None, context_id=None, task_id=None):
        parts = []
        if data is not None:
            parts.append({"data": data, "mediaType": "application/json"})
        if text is not None:
            parts.append({"text": text, "mediaType": "text/plain"})
        message = {"messageId": "msg-" + str(time.time_ns()), "role": "ROLE_USER", "parts": parts}
        if context_id:
            message["contextId"] = context_id
        if task_id:
            message["taskId"] = task_id
        return message

    def last_actor_input(self):
        with self.mock.lock:
            return self.mock.actor_inputs[-1]

    # ---- discovery files -------------------------------------------------------------------------------------------

    def test_card_is_valid_a2a_v1(self):
        status, headers, body = request(self.base + "/.well-known/agent-card.json")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        self.assertIn("max-age=3600", headers.get("Cache-Control", ""))
        self.assertTrue(headers.get("ETag"))
        card = json.loads(body)
        committed = json.loads((ROOT / "agent-card.json").read_text(encoding="utf-8"))
        self.assertEqual(generate_card.validate_card(committed), [])
        self.assertEqual(card["supportedInterfaces"][0]["url"], self.base + "/a2a")
        self.assertEqual(card["skills"], committed["skills"])
        self.assertEqual(card["provider"], committed["provider"])
        self.assertEqual(card["capabilities"], committed["capabilities"])
        self.assertEqual(card["documentationUrl"], "https://apify.com/benthepythondev/x-post-scraper")
        self.assertEqual(card["provider"], {"organization": "benthepythondev", "url": "https://apify.com/benthepythondev"})
        self.assertEqual(len(card["skills"]), 2)
        self.assertEqual({s["id"] for s in card["skills"]}, {"xposts.get_posts", "xposts.engagement_summary"})
        etag = headers["ETag"]
        status2, headers2, body2 = request(
            self.base + "/.well-known/agent-card.json", headers={"If-None-Match": etag}
        )
        self.assertEqual(status2, 304)
        self.assertEqual(body2, b"")

    def test_card_uses_configured_public_url(self):
        card = self.httpd.a2a.card_for("https://agent.example.org")
        self.assertEqual(card["supportedInterfaces"][0]["url"], "https://agent.example.org/a2a")
        catalog = self.httpd.a2a.agents_for("https://agent.example.org")
        self.assertEqual(catalog[0]["url"], "https://agent.example.org/a2a")
        self.assertEqual(catalog[0]["agent_card_url"], "https://agent.example.org/.well-known/agent-card.json")

    def test_agents_catalog_is_valid_array(self):
        status, _, body = request(self.base + "/.well-known/agents.json")
        self.assertEqual(status, 200)
        catalog = json.loads(body)
        self.assertIsInstance(catalog, list)
        self.assertEqual(len(catalog), 1)
        agent = catalog[0]
        for key in ("name", "description", "url", "version", "capabilities", "authentication"):
            self.assertIn(key, agent)
        self.assertEqual(agent["url"], self.base + "/a2a")
        self.assertEqual([c["name"] for c in agent["capabilities"]], ["get_posts", "engagement_summary"])
        for cap in agent["capabilities"]:
            self.assertEqual(cap["input_schema"]["type"], "object")
            self.assertEqual(cap["input_schema"]["properties"]["maxItems"]["maximum"], 100)
            self.assertIn("postUrls", cap["input_schema"]["properties"])

    def test_health_index_aliases_and_404(self):
        status, _, body = request(self.base + "/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "healthy")
        status, _, _ = request(self.base + "/agent-card.json")
        self.assertEqual(status, 200)
        status, _, _ = request(self.base + "/agents.json")
        self.assertEqual(status, 200)
        status, _, _ = request(self.base + "/does-not-exist")
        self.assertEqual(status, 404)
        status, _, _ = request(self.base + "/a2a")
        self.assertEqual(status, 405)
        status, _, _ = request(self.base + "/", "OPTIONS")
        self.assertEqual(status, 204)

    def test_committed_files_match_snapshot(self):
        snapshot = json.loads((ROOT / "data" / "x-post-actor.json").read_text(encoding="utf-8"))
        card = json.loads((ROOT / "agent-card.json").read_text(encoding="utf-8"))
        agents = json.loads((ROOT / "agents.json").read_text(encoding="utf-8"))
        base = card["supportedInterfaces"][0]["url"][: -len("/a2a")]
        self.assertEqual(base, "https://apify-x-post-a2a.example.com")
        self.assertEqual(card, generate_card.build_card(snapshot, base))
        self.assertEqual(agents, generate_card.build_agents(snapshot, base))
        self.assertEqual(card["name"], snapshot["title"])
        self.assertEqual(card["description"], snapshot["description"])
        self.assertEqual(card["version"], snapshot["version"])
        self.assertEqual(card["iconUrl"], snapshot["picture_url"])
        self.assertEqual(snapshot["store_url"], "https://apify.com/benthepythondev/x-post-scraper")

    def test_prose_and_catalog_policy(self):
        for name in ("README.md", "llms.txt", "agent-card.json", "agents.json"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, name)
            self.assertNotIn("\u2013", text, name)
            self.assertNotIn("github.io", text, name)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("https://apify.com/benthepythondev/x-post-scraper", readme)
        for forbidden in ("stripe.com", "gumroad.com", "rapidapi.com", "api.market", "mcpize", "paypal", "lemonsqueezy"):
            self.assertNotIn(forbidden, readme.lower())

    # ---- JSON-RPC core ---------------------------------------------------------------------------------------------

    def test_send_message_search_completed(self):
        response = self.rpc(
            "SendMessage",
            {
                "message": self.search_message(
                    data={
                        "postUrls": [
                            "  https://x.com/NASA/status/2109320622882873464 ",
                            "20",
                            "https://x.com/NASA/status/2109320622882873464",
                        ],
                        "maxItems": 10,
                    }
                )
            },
        )
        self.assertNotIn("error", response)
        task = response["result"]["task"]
        self.assertEqual(task["status"]["state"], "TASK_STATE_COMPLETED")
        self.assertEqual(len(task["artifacts"]), 1)
        artifact = task["artifacts"][0]
        payload = artifact["parts"][0]["data"]
        self.assertEqual(payload["skill"], "xposts.get_posts")
        self.assertEqual(payload["count"], len(FIXTURE_ROWS))
        self.assertEqual(payload["items"], FIXTURE_ROWS)
        self.assertEqual(payload["source"], "https://apify.com/benthepythondev/x-post-scraper")
        self.assertEqual(
            payload["input"],
            {
                "postUrls": ["https://x.com/NASA/status/2109320622882873464", "20"],
                "maxItems": 10,
            },
        )
        self.assertIn("https://apify.com/benthepythondev/x-post-scraper", artifact["parts"][1]["text"])
        self.assertEqual([m["role"] for m in task["history"]], ["ROLE_USER", "ROLE_AGENT"])
        self.assertEqual(task["status"]["message"]["role"], "ROLE_AGENT")
        self.assertEqual(self.last_actor_input()["postUrls"], ["https://x.com/NASA/status/2109320622882873464", "20"])
        self.assertEqual(self.last_actor_input()["maxItems"], 10)

    def test_send_message_text_intent(self):
        response = self.rpc(
            "SendMessage",
            {
                "message": self.search_message(
                    text=(
                        "Fetch these posts, 12 posts max: "
                        "https://x.com/NASA/status/2109320622882873464 and https://twitter.com/jack/status/20 "
                        "plus 2108826911359050211"
                    )
                )
            },
        )
        self.assertNotIn("error", response)
        self.assertEqual(response["result"]["task"]["status"]["state"], "TASK_STATE_COMPLETED")
        sent = self.last_actor_input()
        self.assertEqual(
            sent["postUrls"],
            ["2109320622882873464", "20", "2108826911359050211"],
        )
        self.assertEqual(sent["maxItems"], 12)

    def test_send_message_summary_skill(self):
        response = self.rpc(
            "SendMessage",
            {
                "message": self.search_message(
                    data={
                        "skill": "xposts.engagement_summary",
                        "postUrls": ["https://x.com/NASA/status/2109320622882873464", "20"],
                        "maxItems": 50,
                    }
                )
            },
        )
        self.assertNotIn("error", response)
        task = response["result"]["task"]
        self.assertEqual(task["status"]["state"], "TASK_STATE_COMPLETED")
        payload = task["artifacts"][0]["parts"][0]["data"]
        summary = payload["summary"]
        self.assertEqual(summary["post_count"], 4)
        self.assertEqual(
            summary["totals"],
            {
                "likeCount": 180,
                "retweetCount": 34,
                "replyCount": 8,
                "quoteCount": 3,
                "bookmarkCount": 4,
                "viewCount": 1800,
            },
        )
        self.assertEqual(summary["averages"]["likeCount"], 60.0)
        self.assertEqual(summary["averages"]["retweetCount"], 11.33)
        self.assertEqual(summary["by_author"]["NASA"]["count"], 2)
        self.assertEqual(summary["by_author"]["NASA"]["likeCount"], 100)
        self.assertEqual(summary["by_author"]["SpaceX"]["count"], 1)
        self.assertEqual(summary["by_language"], {"en": 2, "es": 1})
        tags = {item["tag"]: item["count"] for item in summary["top_hashtags"]}
        self.assertEqual(tags, {"space": 2, "falcon9": 1, "hello": 1, "world": 1})
        self.assertEqual(summary["media"], {"posts_with_media": 3, "by_type": {"photo": 2, "video": 2}})
        self.assertEqual(summary["quote_posts"], 1)
        self.assertEqual(summary["repost_posts"], 1)
        self.assertEqual(summary["oldest_post_at"], "2026-03-21T20:50:14Z")
        self.assertEqual(summary["newest_post_at"], "2026-11-01T12:00:00Z")
        text = task["artifacts"][0]["parts"][1]["text"]
        self.assertIn("Totals", text)
        self.assertIn("Posts by author", text)
        self.assertIn("https://apify.com/benthepythondev/x-post-scraper", text)

    def test_send_message_summary_from_text(self):
        response = self.rpc(
            "SendMessage",
            {
                "message": self.search_message(
                    text="Summarize likes and hashtags for https://x.com/NASA/status/2109320622882873464"
                )
            },
        )
        self.assertNotIn("error", response)
        task = response["result"]["task"]
        self.assertEqual(task["status"]["state"], "TASK_STATE_COMPLETED")
        payload = task["artifacts"][0]["parts"][0]["data"]
        self.assertEqual(payload["skill"], "xposts.engagement_summary")
        self.assertEqual(self.last_actor_input()["postUrls"], ["2109320622882873464"])

    def test_accepts_wrapped_input_and_arguments(self):
        response = self.rpc(
            "SendMessage",
            {
                "message": self.search_message(
                    data={"skill": "xposts.get_posts", "input": {"postUrls": ["20"], "maxItems": 5}}
                )
            },
        )
        self.assertNotIn("error", response)
        sent = self.last_actor_input()
        self.assertEqual(sent["postUrls"], ["20"])
        self.assertEqual(sent["maxItems"], 5)
        response = self.rpc(
            "SendMessage",
            {"message": self.search_message(data={"arguments": {"postUrls": ["2108826911359050211"], "maxItems": 3}})},
        )
        self.assertNotIn("error", response)
        sent = self.last_actor_input()
        self.assertEqual(sent["postUrls"], ["2108826911359050211"])
        self.assertEqual(sent["maxItems"], 3)

    def test_invalid_params_errors(self):
        cases = [
            {"postUrls": []},
            {"postUrls": "https://x.com/NASA/status/20"},
            {"postUrls": [1]},
            {"postUrls": ["not a post"]},
            {"postUrls": ["https://x.com/NASA"]},
            {"postUrls": [f"https://x.com/NASA/status/{i}" for i in range(101)]},
            {"postUrls": ["20"], "maxItems": 0},
            {"postUrls": ["20"], "maxItems": 101},
            {"postUrls": ["20"], "maxItems": "10"},
            {"postUrls": ["20"], "maxItems": True},
            {"postUrls": ["20"], "unknown": 1},
            {"postUrls": ["20"], "skill": "xposts.nope"},
        ]
        for data in cases:
            response = self.rpc("SendMessage", {"message": self.search_message(data=data)})
            self.assertEqual(response["error"]["code"], -32602, data)
            self.assertEqual(response["error"]["data"][0]["reason"], "INVALID_PARAMS")

    def test_invalid_message_shapes(self):
        response = self.rpc("SendMessage", {})
        self.assertEqual(response["error"]["code"], -32602)
        response = self.rpc("SendMessage", {"message": {"messageId": "m1", "role": "ROLE_AGENT", "parts": [{"text": "hi"}]}})
        self.assertEqual(response["error"]["code"], -32602)
        response = self.rpc("SendMessage", {"message": {"messageId": "m2", "role": "ROLE_USER", "parts": []}})
        self.assertEqual(response["error"]["code"], -32602)

    def test_task_lifecycle_and_listing(self):
        context_id = "ctx-lifecycle-1"
        sent = self.rpc("SendMessage", {"message": self.search_message(data={"postUrls": ["20"]}, context_id=context_id)})
        task = sent["result"]["task"]
        task_id = task["id"]
        got = self.rpc("GetTask", {"id": task_id})
        self.assertEqual(got["result"]["id"], task_id)
        self.assertEqual(got["result"]["contextId"], context_id)
        self.assertEqual(got["result"]["status"]["state"], "TASK_STATE_COMPLETED")
        listed = self.rpc("ListTasks", {"contextId": context_id, "pageSize": 10, "includeArtifacts": False})
        result = listed["result"]
        self.assertEqual(result["totalSize"], 1)
        self.assertEqual(result["tasks"][0]["id"], task_id)
        self.assertNotIn("artifacts", result["tasks"][0])
        filtered = self.rpc("ListTasks", {"contextId": context_id, "status": "TASK_STATE_COMPLETED"})
        self.assertEqual(filtered["result"]["totalSize"], 1)
        filtered = self.rpc("ListTasks", {"contextId": context_id, "status": "TASK_STATE_FAILED"})
        self.assertEqual(filtered["result"]["totalSize"], 0)

    def test_get_and_cancel_unknown_and_terminal(self):
        missing = self.rpc("GetTask", {"id": "nope"})
        self.assertEqual(missing["error"]["code"], -32001)
        self.assertEqual(missing["error"]["data"][0]["reason"], "TASK_NOT_FOUND")
        cancel_missing = self.rpc("CancelTask", {"id": "nope"})
        self.assertEqual(cancel_missing["error"]["code"], -32001)
        sent = self.rpc("SendMessage", {"message": self.search_message(data={"postUrls": ["20"], "maxItems": 2})})
        task_id = sent["result"]["task"]["id"]
        cancel_done = self.rpc("CancelTask", {"id": task_id})
        self.assertEqual(cancel_done["error"]["code"], -32002)
        self.assertEqual(cancel_done["error"]["data"][0]["reason"], "TASK_NOT_CANCELABLE")

    def test_unknown_method_and_unsupported_capabilities(self):
        response = self.rpc("NopeMethod", {})
        self.assertEqual(response["error"]["code"], -32601)
        for method in ("SendStreamingMessage", "SubscribeToTask", "GetExtendedAgentCard"):
            response = self.rpc(method, {})
            self.assertEqual(response["error"]["code"], -32004, method)
            self.assertEqual(response["error"]["data"][0]["reason"], "UNSUPPORTED_OPERATION")
        response = self.rpc("CreateTaskPushNotificationConfig", {})
        self.assertEqual(response["error"]["code"], -32003)

    def test_version_header(self):
        response = self.rpc("ListTasks", {}, headers={"A2A-Version": "0.3"})
        self.assertEqual(response["error"]["code"], -32009)
        response = self.rpc("ListTasks", {}, headers={"A2A-Version": "1.0"})
        self.assertNotIn("error", response)

    def test_return_immediately_and_cancel(self):
        response = self.rpc(
            "SendMessage",
            {
                "message": self.search_message(data={"postUrls": [SLOW_ID], "maxItems": 5}),
                "configuration": {"returnImmediately": True},
            },
        )
        task = response["result"]["task"]
        task_id = task["id"]
        self.assertIn(task["status"]["state"], ("TASK_STATE_SUBMITTED", "TASK_STATE_WORKING"))
        deadline = time.time() + 3
        while time.time() < deadline:
            with self.mock.lock:
                if self.mock.actor_inputs and SLOW_ID in self.mock.actor_inputs[-1].get("postUrls", []):
                    break
            time.sleep(0.01)
        canceled = self.rpc("CancelTask", {"id": task_id})
        self.assertEqual(canceled["result"]["status"]["state"], "TASK_STATE_CANCELED")
        deadline = time.time() + 3
        while time.time() < deadline and not self.mock.aborts:
            time.sleep(0.01)
        self.assertTrue(self.mock.aborts)
        got = self.rpc("GetTask", {"id": task_id})
        self.assertEqual(got["result"]["status"]["state"], "TASK_STATE_CANCELED")

    def test_return_immediately_completes(self):
        response = self.rpc(
            "SendMessage",
            {
                "message": self.search_message(data={"postUrls": ["20"], "maxItems": 1}),
                "configuration": {"returnImmediately": True},
            },
        )
        task_id = response["result"]["task"]["id"]
        deadline = time.time() + 3
        state = None
        while time.time() < deadline:
            got = self.rpc("GetTask", {"id": task_id})
            state = got["result"]["status"]["state"]
            if state in ("TASK_STATE_COMPLETED", "TASK_STATE_FAILED"):
                break
            time.sleep(0.02)
        self.assertEqual(state, "TASK_STATE_COMPLETED")
        self.assertEqual(got["result"]["artifacts"][0]["parts"][0]["data"]["count"], 4)

    def test_actor_failure_becomes_failed_task(self):
        response = self.rpc("SendMessage", {"message": self.search_message(data={"postUrls": [FAIL_ID]})})
        task = response["result"]["task"]
        self.assertEqual(task["status"]["state"], "TASK_STATE_FAILED")
        self.assertIn("FAILED", task["status"]["message"]["parts"][0]["text"])
        self.assertEqual(task["artifacts"], [])

    def test_json_rpc_protocol_errors(self):
        status, _, body = request(self.base + "/a2a", "POST", raw="{not json")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["error"]["code"], -32700)
        status, _, body = request(self.base + "/a2a", "POST", {"jsonrpc": "1.0", "id": 1, "method": "ListTasks"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["error"]["code"], -32600)
        status, _, body = request(self.base + "/a2a", "POST", [])
        self.assertEqual(json.loads(body)["error"]["code"], -32600)

    def test_batch_requests(self):
        batch = [
            {"jsonrpc": "2.0", "id": 1, "method": "ListTasks", "params": {"pageSize": 5}},
            {"jsonrpc": "2.0", "id": 2, "method": "GetTask", "params": {"id": "missing"}},
        ]
        status, _, body = request(self.base + "/a2a", "POST", batch)
        self.assertEqual(status, 200)
        results = json.loads(body)
        self.assertEqual(len(results), 2)
        self.assertIn("result", results[0])
        self.assertEqual(results[1]["error"]["code"], -32001)

    def test_notification_returns_no_content(self):
        status, _, body = request(
            self.base + "/a2a",
            "POST",
            {"jsonrpc": "2.0", "method": "ListTasks", "params": {}},
        )
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")

    def test_task_history_length_and_pagination(self):
        context_id = "ctx-page-1"
        ids = []
        for idx in range(3):
            sent = self.rpc(
                "SendMessage",
                {"message": self.search_message(data={"postUrls": ["20"], "maxItems": idx + 1}, context_id=context_id)},
            )
            ids.append(sent["result"]["task"]["id"])
        page1 = self.rpc("ListTasks", {"contextId": context_id, "pageSize": 2})
        self.assertEqual(len(page1["result"]["tasks"]), 2)
        self.assertEqual(page1["result"]["totalSize"], 3)
        self.assertTrue(page1["result"]["nextPageToken"])
        page2 = self.rpc(
            "ListTasks", {"contextId": context_id, "pageSize": 2, "pageToken": page1["result"]["nextPageToken"]}
        )
        self.assertEqual(len(page2["result"]["tasks"]), 1)
        self.assertEqual(page2["result"]["nextPageToken"], "")
        got = self.rpc("GetTask", {"id": ids[0], "historyLength": 1})
        self.assertEqual(len(got["result"]["history"]), 1)
        got = self.rpc("GetTask", {"id": ids[0], "historyLength": 0})
        self.assertNotIn("history", got["result"])


class AuthAndConfigTests(unittest.TestCase):
    def setUp(self):
        self.mock = MockApify(("127.0.0.1", 0))
        self.mock_thread = threading.Thread(target=self.mock.serve_forever, daemon=True)
        self.mock_thread.start()
        self.mock_url = f"http://127.0.0.1:{self.mock.server_address[1]}"
        self.httpds = []

    def tearDown(self):
        for httpd in self.httpds:
            httpd.shutdown()
            httpd.server_close()
        self.mock.shutdown()
        self.mock.server_close()

    def make_server(self, token="test-token", bearer_token=""):
        client = server.ApifyClient(
            token=token,
            base_url=self.mock_url,
            actor="benthepythondev~x-post-scraper",
            timeout=5,
            poll_interval=0.01,
        )
        httpd = server.create_server("127.0.0.1", 0, client=client, public_url="", bearer_token=bearer_token)
        self.httpds.append(httpd)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"

    def test_bearer_token_protects_rpc_and_card_declares_scheme(self):
        httpd, base = self.make_server(bearer_token="s3cret")
        message = {"messageId": "m1", "role": "ROLE_USER", "parts": [{"data": {"postUrls": ["20"]}}]}
        payload = {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": message}}
        status, _, _ = request(base + "/a2a", "POST", payload)
        self.assertEqual(status, 401)
        status, _, _ = request(base + "/a2a", "POST", payload, {"Authorization": "Bearer wrong"})
        self.assertEqual(status, 401)
        status, _, body = request(base + "/a2a", "POST", payload, {"Authorization": "Bearer s3cret"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["result"]["task"]["status"]["state"], "TASK_STATE_COMPLETED")
        status, _, card_body = request(base + "/.well-known/agent-card.json")
        self.assertEqual(status, 200)
        card = json.loads(card_body)
        self.assertIn("bearerAuth", card["securitySchemes"])
        self.assertEqual(card["securitySchemes"]["bearerAuth"]["httpAuthSecurityScheme"]["scheme"], "Bearer")
        self.assertEqual(card["securityRequirements"], [{"schemes": {"bearerAuth": {"list": []}}}])

    def test_missing_apify_token_fails_task_with_actionable_message(self):
        _, base = self.make_server(token="")
        message = {"messageId": "m1", "role": "ROLE_USER", "parts": [{"data": {"postUrls": ["20"]}}]}
        status, _, body = request(
            base + "/a2a", "POST", {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": message}}
        )
        self.assertEqual(status, 200)
        task = json.loads(body)["result"]["task"]
        self.assertEqual(task["status"]["state"], "TASK_STATE_FAILED")
        self.assertIn("APIFY_TOKEN", task["status"]["message"]["parts"][0]["text"])

    def test_bad_apify_token_is_failed_not_crash(self):
        _, base = self.make_server(token="wrong-token")
        message = {"messageId": "m1", "role": "ROLE_USER", "parts": [{"data": {"postUrls": ["20"]}}]}
        status, _, body = request(
            base + "/a2a", "POST", {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": message}}
        )
        self.assertEqual(status, 200)
        task = json.loads(body)["result"]["task"]
        self.assertEqual(task["status"]["state"], "TASK_STATE_FAILED")
        self.assertIn("401", task["status"]["message"]["parts"][0]["text"])


class HelperTests(unittest.TestCase):
    def test_build_actor_input(self):
        self.assertEqual(
            server.build_actor_input(
                {
                    "postUrls": [
                        " https://x.com/NASA/status/2109320622882873464 ",
                        "https://mobile.twitter.com/jack/status/20",
                        "2109320622882873464",
                        "2108826911359050211",
                    ],
                }
            ),
            {
                "postUrls": [
                    "https://x.com/NASA/status/2109320622882873464",
                    "https://mobile.twitter.com/jack/status/20",
                    "2108826911359050211",
                ],
                "maxItems": 100,
            },
        )
        self.assertEqual(
            server.build_actor_input({"postUrls": ["20"], "maxItems": 25}),
            {"postUrls": ["20"], "maxItems": 25},
        )

    def test_post_id_of(self):
        self.assertEqual(server.post_id_of("https://x.com/NASA/status/2109320622882873464"), "2109320622882873464")
        self.assertEqual(server.post_id_of("https://twitter.com/jack/status/20"), "20")
        self.assertEqual(server.post_id_of("https://mobile.twitter.com/jack/statuses/20"), "20")
        self.assertEqual(server.post_id_of("20"), "20")
        self.assertIsNone(server.post_id_of("https://x.com/NASA"))
        self.assertIsNone(server.post_id_of("hello"))
        self.assertIsNone(server.post_id_of(""))

    def test_parse_text_handles_x_post_words(self):
        parsed = server._parse_text("Fetch these posts, 12 posts max: https://x.com/NASA/status/2109320622882873464")
        self.assertEqual(parsed.get("postUrls"), ["2109320622882873464"])
        self.assertEqual(parsed.get("maxItems"), 12)
        parsed = server._parse_text(
            "https://twitter.com/jack/status/20 and 2108826911359050211 and maxItems=3"
        )
        self.assertEqual(parsed.get("postUrls"), ["20", "2108826911359050211"])
        self.assertEqual(parsed.get("maxItems"), 3)
        parsed = server._parse_text("just a sentence with 2026 and 5 posts")
        self.assertNotIn("postUrls", parsed)
        self.assertEqual(parsed.get("maxItems"), 5)

    def test_wants_summary_words(self):
        self.assertTrue(server._wants_summary("Summarize engagement for these posts"))
        self.assertTrue(server._wants_summary("how many likes did these tweets get"))
        self.assertFalse(server._wants_summary("Fetch https://x.com/NASA/status/20"))

    def test_post_rows_drops_non_posts(self):
        rows = server._post_rows(
            [
                {"status": "no_results", "message": "nothing"},
                {"type": "user", "id": "1"},
                FIXTURE_ROWS[0],
            ]
        )
        self.assertEqual(rows, [FIXTURE_ROWS[0]])

    def test_summarize_posts_empty(self):
        summary = server.summarize_posts([])
        self.assertEqual(summary["post_count"], 0)
        self.assertEqual(summary["by_author"], {})
        self.assertEqual(summary["top_hashtags"], [])
        self.assertIsNone(summary["averages"]["likeCount"])
        self.assertIsNone(summary["oldest_post_at"])
        self.assertIsNone(summary["newest_post_at"])

    def test_summarize_posts_ignores_missing_fields(self):
        rows = [
            {"status": "no_results"},
            {"type": "tweet", "id": "x", "likeCount": "12", "retweetCount": True, "hashtags": [None, "Tag", ""],
             "createdAt": 123, "author": None, "lang": ""},
        ]
        summary = server.summarize_posts(rows)
        self.assertEqual(summary["post_count"], 1)
        self.assertEqual(summary["totals"]["likeCount"], 12)
        self.assertEqual(summary["totals"]["retweetCount"], 0)
        self.assertEqual(summary["averages"]["retweetCount"], None)
        self.assertEqual(summary["by_author"]["unknown"]["likeCount"], 12)
        self.assertEqual(summary["top_hashtags"], [{"tag": "tag", "count": 1}])
        self.assertEqual(summary["by_language"], {})
        self.assertIsNone(summary["newest_post_at"])


if __name__ == "__main__":
    unittest.main()
