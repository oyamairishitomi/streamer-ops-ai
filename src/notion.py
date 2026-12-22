"""Optional server-side export. Single writer, append only."""
import json
import os
import time
from http.client import HTTPSConnection
from uuid import UUID


class Notion:
    def __init__(self):
        self.source = str(UUID(os.environ["NOTION_DATA_SOURCE_ID"]))
        self.token = os.environ["NOTION_TOKEN"].strip()
        if not self.token or self.token == "replace-me":
            raise ValueError("missing token")

    def post(self, path, body):
        time.sleep(0.4)
        conn = HTTPSConnection("api.notion.com", timeout=15)
        try:
            conn.request("POST", "/v1/" + path, json.dumps(body), {
                "Authorization": "Bearer " + self.token,
                "Notion-Version": "2025-09-03",
                "Content-Type": "application/json",
            })
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"Notion HTTP {response.status}")
            return json.load(response)
        finally:
            conn.close()

    def keys(self):
        body = {"page_size": 100}
        while True:
            page = self.post(f"data_sources/{self.source}/query", body)
            for item in page["results"]:
                title = item["properties"]["Key"]["title"]
                yield "".join(part["plain_text"] for part in title)
            if not page["has_more"]:
                break
            body["start_cursor"] = page["next_cursor"]

    def sync(self, rows):
        seen = set(self.keys())
        added = 0
        for row in rows:
            key = row["platform"] + "|" + row["at"]
            if key in seen:
                continue
            props = {
                "Key": {"title": [{"text": {"content": key}}]},
                "Platform": {"select": {"name": row["platform"]}},
                "At": {"date": {"start": row["at"]}},
            }
            for field in ("connected", "waiting", "unknown", "rate",
                          "moved", "eligible", "transition"):
                props[field] = {"number": row[field]}
            self.post("pages", {
                "parent": {"type": "data_source_id", "data_source_id": self.source},
                "properties": props,
            })
            seen.add(key)
            added += 1
        return added
