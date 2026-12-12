#!/usr/bin/env python3
"""Tiny tools API for qcmh.us.ci: visitor IP + Douyin share-link parser."""
import json, re, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1")

def fetch(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.geturl(), r.read().decode("utf-8", "ignore")

def clean(u):
    return u.replace("\\u002F", "/").replace("\\/", "/").replace("playwm", "play")

def find_videos(obj, out):
    """Recursively collect aweme-like dicts that carry video info."""
    if isinstance(obj, dict):
        v = obj.get("video")
        if isinstance(v, dict) and ("play_addr" in v or "bit_rate" in v):
            out.append(obj)
        for val in obj.values():
            find_videos(val, out)
    elif isinstance(obj, list):
        for item in obj:
            find_videos(item, out)

def options_from_aweme(aweme):
    v = aweme.get("video") or {}
    opts, seen = [], set()
    for br in v.get("bit_rate") or []:
        pa = br.get("play_addr") or {}
        urls = pa.get("url_list") or []
        if not urls:
            continue
        h = pa.get("height") or br.get("height") or 0
        w = pa.get("width") or br.get("width") or 0
        fps = br.get("fps") or v.get("fps") or ""
        label = br.get("gear_name") or (f"{h}P" if h else "标清")
        key = (label, w, h)
        if key in seen:
            continue
        seen.add(key)
        opts.append({"label": label, "width": w, "height": h,
                     "fps": fps, "url": clean(urls[0])})
    if not opts:
        pa = v.get("play_addr") or {}
        urls = pa.get("url_list") or []
        if urls:
            opts.append({"label": "原画", "width": pa.get("width") or v.get("width") or 0,
                         "height": pa.get("height") or v.get("height") or 0,
                         "fps": v.get("fps") or "", "url": clean(urls[0])})
    # highest resolution first; mark the top one as 原画
    opts.sort(key=lambda o: (o["height"], o["width"]), reverse=True)
    if opts and len(opts) > 1:
        opts[0] = dict(opts[0], label="原画 " + opts[0]["label"])
    return opts

def parse_douyin(text):
    m = re.search(r"https?://[^\s]+", text)
    if not m:
        return {"ok": False, "error": "没找到链接，把抖音分享文案整段粘贴进来"}
    try:
        final, _ = fetch(m.group(0))
    except Exception as e:
        return {"ok": False, "error": f"打开分享链接失败：{e}"}
    m = (re.search(r"/video/(\d+)", final) or re.search(r"modal_id=(\d+)", final)
         or re.search(r"aweme_id=(\d+)", final) or re.search(r"item_ids=(\d+)", final))
    if not m:
        if "/user/" in final or "sec_uid" in final:
            return {"ok": False, "error": "这是主页分享链接，不是视频链接。在抖音里打开具体视频，点分享复制链接再粘贴"}
        return {"ok": False, "error": "没解析到视频 ID，确认粘贴的是视频分享链接"}
    vid = m.group(1)
    try:
        _, html = fetch(f"https://www.iesdouyin.com/share/video/{vid}/")
    except Exception as e:
        return {"ok": False, "error": f"获取视频信息失败：{e}"}

    title, options = "", []
    rm = re.search(r"window\._ROUTER_DATA\s*=\s*(\{.*?\})\s*</script>", html, re.S)
    if rm:
        try:
            data = json.loads(rm.group(1))
            found = []
            find_videos(data, found)
            for aweme in found:
                options = options_from_aweme(aweme)
                if options:
                    title = aweme.get("desc") or ""
                    break
        except Exception:
            pass
    if not options:  # regex fallback
        m2 = re.search(r'(https?://[^"\\]+?/playwm/[^"\\]+)', html)
        if m2:
            options = [{"label": "原画", "width": 0, "height": 0,
                        "fps": "", "url": clean(m2.group(1))}]
    if not options:
        return {"ok": False, "error": "抖音改版或触发了反爬，这条暂时解析不了，换一条试试"}
    return {"ok": True, "video_id": vid, "title": title[:120], "options": options}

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
