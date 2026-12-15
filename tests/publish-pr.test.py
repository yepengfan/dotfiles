"""Exercise the publisher CLI with disposable Git repos and simulated GitHub."""

import datetime
import http.server
import json
import pathlib
import subprocess
import tempfile
import threading
import unittest


SOURCE = pathlib.Path(__file__).resolve().parents[1] / "hosts/yepengfan/files/bin/publish-pr"
REPO = "yepengfan/dotfiles"
ROUTE = "/repos/" + REPO
PR = ROUTE + "/pulls/6"
PR_URL = "https://github.com/" + REPO + "/pull/6"
ROOT_ID = 4923284465
ROOT = f"{ROUTE}/pulls/comments/{ROOT_ID}"
REPLIES = f"{PR}/comments/{ROOT_ID}/replies"
BODY = "Fixed in abc123. Verified with the CLI tests."
BOT = {"login": "yepengfan[bot]", "id": 355973379}


class Handler(http.server.BaseHTTPRequestHandler):
    def handle_request(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"]))) if self.headers.get(
            "Content-Length") else None
        try:
            status, result = self.server.scenario.github(self.command, self.path, data)
        except Exception as error:
            self.server.errors.append(error)
            status, result = 500, None
        if status is None:
            self.close_connection = True
            return
        self.send_response(status)
        self.end_headers()
        if result is not None:
            self.wfile.write(json.dumps(result).encode())

    do_GET = do_PATCH = do_POST = do_DELETE = handle_request

    def log_message(self, *args):
        pass


class PublisherTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = pathlib.Path(temp.name)
        self.worktree = self.temp / "worktree"
        self.remote = self.temp / "remote.git"
        self.git("init", "-q", "-b", "feature", self.worktree, cwd=self.temp)
        self.git("init", "-q", "--bare", self.remote, cwd=self.temp)
        self.git("remote", "add", "origin", "https://github.com/" + REPO + ".git")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "test", "--allow-empty")
        self.head = self.git("rev-parse", "HEAD")
        config = self.temp / ".config/github-apps/yepeng-ai-developer/dotfiles"
        config.mkdir(parents=True)
        (config / "session.json").write_text(json.dumps({
            "owner": "yepengfan", "repository": "dotfiles", "botLogin": BOT["login"],
            "clientId": "fake", "appId": 7, "installationId": 8, "repositoryId": 9,
        }))
        self.key = subprocess.check_output(
            ["/usr/bin/openssl", "genrsa", "2048"], stderr=subprocess.DEVNULL).decode()
        self.repository = {"id": 9, "full_name": REPO, "default_branch": "main"}
        self.pr = {"number": 6, "base": {"repo": {"id": 9}}, "body": "Previous", "user": BOT,
                   "head": {"repo": {"id": 9}, "ref": "feature"}, "requested_reviewers": [],
                   "issue_url": "https://api.github.com" + ROUTE + "/issues/6", "html_url": PR_URL}
        self.root = {"id": ROOT_ID, "pull_request_url": "https://api.github.com" + PR,
                     "body": "Review", "user": {"login": "reviewer"}}
        self.reply = {**self.root, "id": ROOT_ID + 1, "in_reply_to_id": ROOT_ID, "body": BODY, "user": BOT,
                      "html_url": f"{PR_URL}#discussion_r{ROOT_ID + 1}"}
        self.comments = [self.root]
        self.thread = {"id": "PRRT_expected", "isResolved": False,
                       "comments": {"nodes": [{"fullDatabaseId": str(ROOT_ID)}]}}
        self.calls = []
        self.permissions = {}
        self.created = False
        self.lose_reply_response = False
        self.hide_reply = False
        self.reject_reply = False
        self.lose_resolve_response = False
        self.paginate_threads = False
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        server.scenario = self
        server.errors = []
        self.server = server
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server_thread.join)
        self.addCleanup(server.shutdown)

        # Use the normal shell, Python entry point, parser and HTTP client. Redirect
        # only external dependencies in a disposable copy, with no Vault invocation.
        boot = f"""
import http.client
import pwd
import subprocess
from types import SimpleNamespace

def test_connection(host, timeout):
    assert host == "api.github.com", host
    return http.client.HTTPConnection("127.0.0.1", {server.server_port}, timeout=timeout)

http.client.HTTPSConnection = test_connection
pwd.getpwuid = lambda uid: SimpleNamespace(pw_dir={str(self.temp)!r})
real_run = subprocess.run

def test_run(args, **kwargs):
    if args[:2] == ["/usr/bin/git", "push"]:
        assert args[-2] == {"https://github.com/" + REPO + ".git"!r}, args
        assert kwargs["env"]["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraHeader"
        args = [*args[:-2], {str(self.remote)!r}, args[-1]]
    return real_run(args, **kwargs)

subprocess.run = test_run
"""
        self.script = self.temp / "publish-pr"
        launcher, program = SOURCE.read_text().split("<<'PY'\n", 1)
        self.script.write_text(launcher + "<<'PY'\n" + boot + program)

    def git(self, *args, cwd=None):
        return subprocess.check_output(["/usr/bin/git", *args], cwd=cwd or self.worktree,
                                       text=True).strip()

    def cli(self, *args, succeeds=True):
        start = len(self.calls)
        result = subprocess.run(
            ["/bin/dash", self.script, *map(str, args)], cwd=self.worktree,
            env={"GITHUB_APP_YEPENG_AI_DEVELOPER_PRIVATE_KEY": self.key},
            text=True, capture_output=True, timeout=10)
        self.assertFalse(self.server.errors, self.server.errors)
        self.assertEqual(result.returncode == 0, succeeds, result.stderr)
        calls = self.calls[start:]
        if any(path.endswith("/access_tokens") for _, path, _ in calls):
            self.assertEqual(calls[-1], ("DELETE", "/installation/token", None))
        return result

    def github(self, method, path, data):
        self.calls.append((method, path, data))
        request = method, path
        if request == ("GET", "/app"):
            return 200, {"id": 7, "slug": "yepengfan", "owner": {"login": "yepengfan"}}
        if request == ("GET", ROUTE + "/installation"):
            return 200, {"id": 8, "app_id": 7, "account": {"login": "yepengfan"}, "suspended_at": None}
        if request == ("POST", "/app/installations/8/access_tokens"):
            self.assertEqual(data["repository_ids"], [9])
            self.permissions = data["permissions"]
            expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
            return 201, {"token": "fake", "expires_at": expires.isoformat(), "permissions": self.permissions}
        if request == ("GET", "/installation/repositories"):
            return 200, {"total_count": 1, "repositories": [self.repository]}
        if request == ("DELETE", "/installation/token"):
            return 204, None
        if method == "GET" and path.startswith(ROUTE + "/pulls?"):
            return 200, [self.pr] if self.created else []
        if request == ("POST", ROUTE + "/pulls"):
            self.assertEqual(data, {"title": "Feature", "body": "Details", "head": "feature", "base": "main"})
            self.created = True
            return 201, self.pr
        if request == ("GET", ROUTE + "/git/ref/heads/feature"):
            return 200, {"object": {"sha": self.git("rev-parse", "refs/heads/feature", cwd=self.remote)}}
        if request == ("POST", PR + "/requested_reviewers"):
            self.assertEqual(data, {"reviewers": ["yepengfan"]})
            self.pr["requested_reviewers"] = [{"login": "yepengfan"}]
            return 201, self.pr
        if request == ("GET", PR + "/requested_reviewers"):
            return 200, {"users": self.pr["requested_reviewers"]}
        if request == ("GET", PR):
            return 200, self.pr
        if request == ("PATCH", PR):
            self.assertEqual(list(data), ["body"])
            self.pr.update(data)
            return 200, self.pr
        if request == ("POST", ROUTE + "/issues/6/comments"):
            self.assertEqual(data, {"body": "Conversation"})
            return 201, {"user": BOT, "issue_url": self.pr["issue_url"], "html_url": PR_URL + "#issuecomment-1"}
        if request == ("GET", ROOT):
            return 200, self.root
        if method == "GET" and path.startswith(PR + "/comments?per_page=100&page="):
            offset = (int(path.rsplit("=", 1)[1]) - 1) * 100
            return 200, (self.comments[:1] if self.hide_reply else self.comments)[offset:offset + 100]
        if request == ("POST", REPLIES):
            self.assertEqual(data, {"body": BODY})
            if self.reject_reply:
                return 422, None
            self.comments.append(self.reply)
            return (None, None) if self.lose_reply_response else (201, self.reply)
        if request == ("POST", "/graphql"):
            if "reviewThreads(" in data["query"]:
                cursor = data["variables"]["cursor"]
                self.assertIn(cursor, (None, "next") if self.paginate_threads else (None,))
                self.assertEqual(data["variables"], {
                    "owner": "yepengfan", "repo": "dotfiles", "number": 6, "cursor": cursor,
                })
                first_page = self.paginate_threads and cursor is None
                return 200, {"data": {"repository": {"nameWithOwner": REPO, "pullRequest": {
                    "number": 6, "reviewThreads": {
                        "nodes": [] if first_page else [self.thread],
                        "pageInfo": {"hasNextPage": first_page, "endCursor": "next" if first_page else None},
                    },
                }}}}
            self.assertIn("resolveReviewThread(", data["query"])
            self.assertEqual(data["variables"], {"id": "PRRT_expected"})
            self.thread["isResolved"] = True
            return (None, None) if self.lose_resolve_response else (200, {"data": {"resolveReviewThread": {
                "thread": {**self.thread, "pullRequest": {"number": 6, "repository": {"nameWithOwner": REPO}}},
            }}})
        self.fail(f"Unexpected GitHub request {request}")

    def test_existing_commands(self):
        self.assertIn("Verified yepengfan[bot]", self.cli("--check").stdout)
        for _ in range(2):
            self.assertEqual(self.cli("--title", "Feature", "--body", "Details").stdout.strip(), PR_URL)
        self.assertEqual(self.git("rev-parse", "refs/heads/feature", cwd=self.remote), self.head)
        self.assertEqual(sum(call[:2] == ("POST", ROUTE + "/pulls") for call in self.calls), 1)
        self.assertEqual(self.permissions, {"contents": "write", "metadata": "read", "pull_requests": "write"})
        self.assertIn("#issuecomment-", self.cli("comment", 6, "--body", "Conversation").stdout)
        self.assertEqual(self.permissions, {"metadata": "read", "pull_requests": "write"})

    def test_edit_description_only_and_retry(self):
        for _ in range(2):
            self.assertEqual(self.cli("edit", 6, "--body", "New description").stdout.strip(), PR_URL)
        patches = [data for method, _, data in self.calls if method == "PATCH"]
        self.assertEqual(patches, [{"body": "New description"}])
        self.assertEqual(self.permissions, {"metadata": "read", "pull_requests": "write"})
        self.pr["user"] = {"login": "yepengfan", "id": 1}
        self.assertIn("bot-authored", self.cli("edit", 6, "--body", "Other", succeeds=False).stderr)
        self.assertEqual(self.pr["body"], "New description")

    def test_reply_and_resolve_retry(self):
        for _ in range(2):
            self.assertEqual(self.cli("reply", 6, ROOT_ID, "--body", BODY).stdout.strip(), self.reply["html_url"])
            self.assertEqual(self.cli("resolve", 6, ROOT_ID, "--body", BODY).stdout.strip(), self.reply["html_url"])
        self.assertEqual(self.comments, [self.root, self.reply])
        self.assertEqual(sum("resolveReviewThread(" in (data or {}).get("query", "")
                             for _, _, data in self.calls), 1)

    def test_lost_reply_response_never_reposts(self):
        self.lose_reply_response = True
        self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.hide_reply = True
        result = self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.assertIn("Previous reply attempt is not visible", result.stderr)
        self.hide_reply = False
        self.assertIn("#discussion_r", self.cli("reply", 6, ROOT_ID, "--body", BODY).stdout)
        self.assertEqual(self.comments, [self.root, self.reply])

    def test_rejected_reply_and_lost_resolution_can_retry(self):
        self.reject_reply = True
        self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.reject_reply = False
        self.cli("reply", 6, ROOT_ID, "--body", BODY)
        self.lose_resolve_response = True
        self.cli("resolve", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.cli("resolve", 6, ROOT_ID, "--body", BODY)
        self.assertEqual(sum("resolveReviewThread(" in (data or {}).get("query", "")
                             for _, _, data in self.calls), 1)

    def test_wrong_repo_pr_and_thread_reject_mutation(self):
        self.git("remote", "set-url", "origin", "https://github.com/another-owner/dotfiles.git")
        self.assertIn("Expected a yepengfan HTTPS origin", self.cli("edit", 6, "--body", BODY, succeeds=False).stderr)
        self.assertEqual(self.calls, [])
        self.git("remote", "set-url", "origin", "https://github.com/" + REPO + ".git")
        self.repository["id"] = 10
        self.assertIn("scope mismatch", self.cli("edit", 6, "--body", BODY, succeeds=False).stderr)
        self.repository["id"] = 9
        self.pr["number"] = 7
        self.assertIn("number mismatch", self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False).stderr)
        self.pr["number"] = 6
        self.pr["base"]["repo"]["id"] = 10
        self.assertIn("repository or number mismatch", self.cli("edit", 6, "--body", BODY, succeeds=False).stderr)
        self.pr["base"]["repo"]["id"] = 9
        self.root["pull_request_url"] += "0"
        self.assertIn("first review comment", self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False).stderr)
        self.root["pull_request_url"] = self.reply["pull_request_url"]
        self.root["in_reply_to_id"] = ROOT_ID - 1
        self.assertIn("first review comment", self.cli("reply", 6, ROOT_ID, "--body", BODY, succeeds=False).stderr)
        del self.root["in_reply_to_id"]
        self.comments.append(self.reply)
        self.thread["comments"]["nodes"][0]["fullDatabaseId"] = ROOT_ID + 1
        self.assertIn("No thread starts", self.cli("resolve", 6, ROOT_ID, "--body", BODY, succeeds=False).stderr)
        self.assertFalse(any(method == "PATCH" or path == REPLIES
                             or "resolveReviewThread(" in (data or {}).get("query", "")
                             for method, path, data in self.calls))

    def test_resolve_requires_matching_bot_reply_on_same_thread(self):
        self.comments += [{**self.reply, "in_reply_to_id": ROOT_ID + 7},
                          {**self.reply, "user": self.root["user"]},
                          {**self.reply, "body": "Different fix"}]
        result = self.cli("resolve", 6, ROOT_ID, "--body", BODY, succeeds=False)
        self.assertIn("matching bot reply", result.stderr)
        self.assertFalse(any(path == "/graphql" for _, path, _ in self.calls))

    def test_reply_and_thread_on_later_pages(self):
        self.comments += [{**self.root, "id": ROOT_ID + index} for index in range(2, 101)]
        self.comments.append(self.reply)
        self.paginate_threads = True
        self.cli("reply", 6, ROOT_ID, "--body", BODY)
        self.cli("resolve", 6, ROOT_ID, "--body", BODY)
        self.assertTrue(self.thread["isResolved"])
        self.assertFalse(any(path == REPLIES for _, path, _ in self.calls))


if __name__ == "__main__":
    unittest.main()
