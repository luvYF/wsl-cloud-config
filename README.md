# WSL → GitHub / Cloudflare 迁移包

## 当前 WSL 状态（2026-12-25 已清理）

- 小红书整套（`xhs-dash` / `xhs-crawl3` / `xhs-pg` / `n8n` / `xhs-worker.service` / `mcp-guard.sh` cron / `/opt/xhs*` / `~/xhs-ops`）已彻底删除
- 其余闲置容器、镜像、卷、1Panel 备份与升级残留、journal、snap 已清理；磁盘从 36G 降到 3.2G，内存占用 807Mi
- 1Panel 已停用（保留安装，可 `systemctl enable --now 1panel-core 1panel-agent` 恢复）
- 已装 `gh 2.45.0` 和 `cloudflared 2026.12.2`
- 网络：`networkingMode=mirrored` + `autoProxy=true`，代理自动继承 Windows `127.0.0.1:7890`

## 为什么还没真正推上云

本机没有 GitHub token，也没有 Cloudflare 账号凭据（Windows 凭据管理器里只有 Gitee 和 Colab），因此无法执行 `gh auth login` / `cloudflared tunnel login`。补齐凭据后按下面三步即可完成上线。

## 1. GitHub：配置仓库 + Pages + Actions

```bash
gh auth login --web
gh repo create wsl-cloud-config --private --source . --remote origin --push
```

把 `config/` 下两个文件放回原位（仅在新装 WSL 时）：

```bash
cp config/.wslconfig "$USERPROFILE/.wslconfig"   # 在 Windows PowerShell 执行
sudo cp config/wsl.conf /etc/wsl.conf            # 在 WSL 执行
```

`.github/workflows/pages.yml` 会把 `docs/index.html` 发布到 GitHub Pages，用于替代原来本地 `xhs-dash` 那类静态看板；定时逻辑用 `schedule.yml` 模板（GitHub Actions 最短 5 分钟，比原来 10 分钟 cron 更密）。

## 2. Cloudflare：Tunnel + Access（免开放入站端口）

```bash
# 用一次性令牌（推荐，无需浏览器登录）
sudo mkdir -p /etc/cloudflared
sudo install -m 600 /dev/null /etc/cloudflared/token
sudo sh -c 'echo "TUNNEL_TOKEN=你的令牌" > /etc/cloudflared/token'
sudo install -m 644 systemd/cloudflared-tunnel.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cloudflared-tunnel
cloudflared tunnel info <TUNNEL_NAME>
```

`cloudflared/config.yml` 默认不暴露任何服务（全 404），需要时再加 ingress，例如把 WSL 的 SSH 通过 Cloudflare Access 暴露：

```yaml
ingress:
  - hostname: wsl.example.com
    service: ssh://localhost:22
  - service: http_status:404
```

客户端连接：`cloudflared access ssh --hostname wsl.example.com`。这样 WSL 不需要在 Windows 局域网监听 `22` / `27066` 等端口。

## 3. 回滚 1Panel（如需）

```bash
sudo systemctl enable --now 1panel-core 1panel-agent
```
