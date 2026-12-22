from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .demo import demo


def table(headers, rows):
    head = "".join(f"<th>{h}</th>" for h in headers.split())
    body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row)
                   + "</tr>" for row in rows)
    return f"<div><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def pct(value):
    return "—" if value is None else f"{value:.1%}"


def render():
    market, monthly = demo()
    events = {"warning": "注意", "alert": "危険警報", "recovered": "回復", None: ""}
    history = table("観測日時 媒体 接続 待機 不明 接続率 移行/対象 移行率 通知",
                    [(r["at"], r["platform"], r["connected"], r["waiting"],
                      r["unknown"], pct(r["rate"]), f'{r["moved"]}/{r["eligible"]}',
                      pct(r["transition"]), events[r["event"]]) for r in market])
    summary = table("月 媒体 稼働(分) 待機(分) 売上 実効時給",
                    [(r["month"], r["platform"], r["online"], r["waiting"], r["sales"],
                      "—" if r["hourly"] is None else f'{r["hourly"]:,.0f}') for r in monthly])
    template = Path(__file__).with_name("index.html").read_text(encoding="utf8")
    return template.replace("<!--summary-->", summary).replace("<!--history-->", history).encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(self.server.page)))
        self.end_headers()
        self.wfile.write(self.server.page)

    def log_message(self, *args):
        pass


def server(port=8765):
    httpd = HTTPServer(("localhost", port), Handler)
    httpd.page = render()
    return httpd


if __name__ == "__main__":
    with server() as app:
        print("localhost:8765")
        app.serve_forever()
