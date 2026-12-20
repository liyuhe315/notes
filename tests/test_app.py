"""接口验收测试：python -m unittest discover -s tests -v

测试使用临时数据库，不会改动项目里的 treehole.db。
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402

STUDENT_ID = "2023888"


class TreeHoleApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        db_path = Path(self.tmp.name) / "test.db"
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": str(db_path),
                "STUDENT_ID": STUDENT_ID,
            }
        )
        self.client = self.app.test_client()
        self.base = f"/{STUDENT_ID}"

    def tearDown(self):
        self.tmp.cleanup()

    # ---------- 页面路由 ----------
    def test_index_is_served_under_student_id(self):
        resp = self.client.get(f"{self.base}/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/html", resp.headers["Content-Type"])
        self.assertIn("树洞", resp.get_data(as_text=True))

    def test_static_assets_are_reachable(self):
        for name in ("style.css", "script.js"):
            resp = self.client.get(f"{self.base}/static/{name}")
            self.assertEqual(resp.status_code, 200, name)
            resp.close()

    def test_root_redirects_to_student_id(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn(self.base, resp.headers["Location"])

    # ---------- 留言 ----------
    def test_create_and_list_messages(self):
        resp = self.client.post(
            f"{self.base}/api/messages",
            json={"nickname": "晚风", "content": "今天有点累"},
        )
        self.assertEqual(resp.status_code, 201)
        created = resp.get_json()
        self.assertEqual(created["nickname"], "晚风")
        self.assertEqual(created["likes"], 0)
        self.assertIn("province", created)

        listing = self.client.get(f"{self.base}/api/messages").get_json()
        self.assertEqual(len(listing), 1)
        self.assertEqual(listing[0]["content"], "今天有点累")

    def test_create_rejects_empty_fields(self):
        for payload in ({"nickname": "", "content": "x"}, {"nickname": "a", "content": ""}):
            resp = self.client.post(f"{self.base}/api/messages", json=payload)
            self.assertEqual(resp.status_code, 400)
            self.assertIn("error", resp.get_json())

    def test_create_rejects_too_long_content(self):
        resp = self.client.post(
            f"{self.base}/api/messages",
            json={"nickname": "a", "content": "字" * 201},
        )
        self.assertEqual(resp.status_code, 400)

    # ---------- 点赞 ----------
    def test_like_increments_and_persists(self):
        created = self.client.post(
            f"{self.base}/api/messages",
            json={"nickname": "小明", "content": "哈哈"},
        ).get_json()
        msg_id = created["id"]

        first = self.client.post(f"{self.base}/api/messages/{msg_id}/like")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.get_json()["likes"], 1)

        second = self.client.post(f"{self.base}/api/messages/{msg_id}/like")
        self.assertEqual(second.get_json()["likes"], 2)

        # 刷新页面（重新查询）后点赞数仍在
        listing = self.client.get(f"{self.base}/api/messages").get_json()
        self.assertEqual(listing[0]["likes"], 2)

    def test_like_missing_message_returns_404(self):
        resp = self.client.post(f"{self.base}/api/messages/9999/like")
        self.assertEqual(resp.status_code, 404)

    # ---------- 删除 ----------
    def test_delete_message(self):
        msg_id = self.client.post(
            f"{self.base}/api/messages",
            json={"nickname": "a", "content": "待删除"},
        ).get_json()["id"]

        resp = self.client.delete(f"{self.base}/api/messages/{msg_id}")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()["success"])

        again = self.client.delete(f"{self.base}/api/messages/{msg_id}")
        self.assertEqual(again.status_code, 404)
        self.assertEqual(self.client.get(f"{self.base}/api/messages").get_json(), [])

    # ---------- 元信息 ----------
    def test_meta_exposes_student_id(self):
        data = self.client.get(f"{self.base}/api/meta").get_json()
        self.assertEqual(data["student_id"], STUDENT_ID)
        self.assertEqual(data["max_content"], 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
