# 琼窗工具箱 · qcmh-tools

[qcmh.us.ci](https://qcmh.us.ci) 的源代码：一个免费在线工具集合站，跑在一台 AWS Free Plan 的 t3.micro 上（悉尼区），nginx + Let's Encrypt HTTPS。

## 工具列表（27 个）

- 🌐 **网络工具**：抖音无水印解析、IP 查询、二维码生成、DNS 查询
- 🔤 **编解码**：Base64、URL 编解码、JSON 格式化、哈希计算、JWT 解析
- 🛠️ **开发工具**：时间戳转换、密码生成、字数统计、正则测试、UUID 生成、进制转换、颜色转换
- 🍀 **生活工具**：图片压缩、BMI 计算、单位换算、随机抽奖
- 💼 **办公工具**：金额大写、日期计算、个税计算、房贷计算、天气查询、汇率换算、文本处理、文字转语音、番茄钟

绝大多数工具在浏览器本地运行，不上传数据；抖音解析走服务器端小 API（`api/server.py`，systemd 服务 `tools-api`，nginx `/api/` 反代）。

## 文件

- `index.html` — 全部前端（单文件，含样式与脚本）
- `api/server.py` — 工具 API（访客 IP、抖音分享链接解析）

## 部署

```bash
# 前端
cp index.html /var/www/html/index.html
# API
cp api/server.py /opt/tools-api/server.py
systemctl restart tools-api
```

由 Muse 托管维护，每次更新同步推送到本仓库。
