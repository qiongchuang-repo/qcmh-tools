#!/usr/bin/env python3
"""Tiny tools API for qcmh.us.ci: visitor IP + Douyin share-link parser."""
import json, re, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1")

def fetch(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.geturl(), r.read().decode("utf-8", "ignore")

def parse_douyin(text):
    m = re.search(r"https?://[^\s]+", text)
    if not m:
        return {"ok": False, "error": "没找到链接，把抖音分享文案整段粘贴进来"}
    url = m.group(0)
    try:
        final, _ = fetch(url)
    except Exception as e:
        return {"ok": False, "error": f"打开分享链接失败：{e}"}
    vid = None
    m = (re.search(r"/video/(\d+)", final) or re.search(r"modal_id=(\d+)", final)
         or re.search(r"aweme_id=(\d+)", final) or re.search(r"item_ids=(\d+)", final))
    if m:
        vid = m.group(1)
    if not vid:
        if "/user/" in final or "sec_uid" in final:
            return {"ok": False, "error": "这是主页分享链接，不是视频链接。在抖音里打开具体视频，点分享复制链接再粘贴"}
        return {"ok": False, "error": "没解析到视频 ID，确认粘贴的是视频分享链接"}
    try:
        _, html = fetch(f"https://www.iesdouyin.com/share/video/{vid}/")
    except Exception as e:
        return {"ok": False, "error": f"获取视频信息失败：{e}"}
    # play_addr url_list inside embedded JSON
    m = re.search(r'"play_addr"\s*:\s*\{[^}]*"url_list"\s*:\s*\[\s*"([^"]+)"', html)
    if not m:
        m = re.search(r'(https?://[^"\\]+?/playwm/[^"\\]+)', html)
    if not m:
        return {"ok": False, "error": "抖音改版或触发了反爬，这条暂时解析不了，换一条试试"}
    play = m.group(1).replace("\\u002F", "/").replace("\\/", "/")
    play = play.replace("playwm", "play")
    title = ""
    tm = re.search(r'"desc"\s*:\s*"([^"]{1,120})"', html)
    if tm:
        title = tm.group(1)
    return {"ok": True, "video_id": vid, "title": title, "url": play}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/api/ip":
            ip = self.headers.get("X-Real-IP") or self.client_address[0]
            self.send_json({"ip": ip, "ua": self.headers.get("User-Agent", "")})
        elif u.path == "/api/douyin":
            q = urllib.parse.parse_qs(u.query)
            self.send_json(parse_douyin(q.get("url", [""])[0]))
        else:
            self.send_json({"ok": False, "error": "not found"}, 404)

if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8899), H).serve_forever()
