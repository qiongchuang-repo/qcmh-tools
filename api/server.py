#!/usr/bin/env python3
"""Tiny tools API for qcmh.us.ci: visitor IP + Douyin share-link parser.
Parser uses Douyin's app detail endpoint (api.amemv.com), no cookie/signature.
Method reference: github.com/jiuhunwl/short_videos (MIT)."""
import json, re, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

MOBILE_UA = ("Mozilla/5.0 (Linux; Android 13; 2210132C Build/TKQ1.220829.002) "
             "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36")
DESKTOP_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36")

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def resolve(url, ua, timeout=15):
    """Follow redirects by header only; never download page bodies."""
    opener = urllib.request.build_opener(_NoRedirect)
    for _ in range(5):
        req = urllib.request.Request(url, headers={"User-Agent": ua})
        try:
            with opener.open(req, timeout=timeout) as r:
                return r.geturl()
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location")
            if e.code in (301, 302, 303, 307, 308) and loc:
                url = urllib.parse.urljoin(url, loc)
                continue
            raise
    return url

def parse_douyin(text):
    m = re.search(r"https?://[^\s\"'<>]+", text)
    if not m:
        return {"ok": False, "error": "没找到链接，把抖音分享文案整段粘贴进来"}
    url = m.group(0).rstrip("'\"，。；,.;")
    try:
        final = resolve(url, DESKTOP_UA)
    except Exception as e:
        return {"ok": False, "error": f"打开分享链接失败：{e}"}
    m = (re.search(r"/video/(\d+)", final) or re.search(r"/note/(\d+)", final)
         or re.search(r"modal_id=(\d+)", final) or re.search(r"aweme_id=(\d+)", final))
    if not m:
        if "/user/" in final or "sec_uid" in final:
            return {"ok": False, "error": "这是主页分享链接，不是视频链接。在抖音里打开具体视频，点分享复制链接再粘贴"}
        return {"ok": False, "error": "没解析到视频 ID，确认粘贴的是视频分享链接"}
    vid = m.group(1)

    api = ("https://api.amemv.com/aweme/v1/aweme/detail/?" + urllib.parse.urlencode({
        "aweme_id": vid, "aid": "6383", "device_platform": "web",
        "version_code": "190500", "version_name": "19.5.0"}))
    try:
        req = urllib.request.Request(api, headers={
            "User-Agent": MOBILE_UA, "Accept": "application/json, text/plain, */*"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8", "ignore"))
    except Exception as e:
        return {"ok": False, "error": f"获取视频信息失败：{e}"}

    detail = data.get("aweme_detail") or {}
    if not detail:
        fd = data.get("filter_detail") or {}
        return {"ok": False, "error": fd.get("detail_msg") or "作品不见了，可能已删除或设为私密"}
    v = detail.get("video") or {}

    # one option per height: highest bitrate, prefer non-H265 for compatibility
    best = {}
    for br in v.get("bit_rate") or []:
        pa = br.get("play_addr") or {}
        urls = pa.get("url_list") or []
        h, w = pa.get("height") or 0, pa.get("width") or 0
        if not urls or not h:
            continue
        score = (0 if br.get("is_h265") else 1, br.get("bit_rate") or 0)
        if h not in best or score > best[h][0]:
            best[h] = (score, {
                "label": f"{min(w, h)}P", "width": w, "height": h,
                "fps": br.get("FPS") or "",
                "size_mb": round((pa.get("data_size") or 0) / 1048576, 1),
                "url": urls[0].replace("playwm", "play")})
    options = [best[h][1] for h in sorted(best, reverse=True)]
    if not options:
        pa = v.get("play_addr") or {}
        urls = pa.get("url_list") or []
        if urls:
            options = [{"label": "原画", "width": pa.get("width") or 0,
                        "height": pa.get("height") or 0, "fps": "",
                        "size_mb": round((pa.get("data_size") or 0) / 1048576, 1),
                        "url": urls[0].replace("playwm", "play")}]
    if not options:
        return {"ok": False, "error": "这条可能是图集，暂不支持解析"}
    if len(options) > 1:
        options[0] = dict(options[0], label="原画 " + options[0]["label"])
    return {"ok": True, "video_id": vid,
            "title": (detail.get("desc") or "")[:120], "options": options}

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
