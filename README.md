# WSL → GitHub / Cloudflare 迁移包

## 当前 WSL 状态（2026-12-25 已清理）

- 小红书整套（`xhs-dash` / `xhs-crawl3` / `xhs-pg` / `n8n` / `xhs-worker.service` / `mcp-guard.sh` cron / `/opt/xhs*` / `~/xhs-ops`）已彻底删除
- 其余闲置容器、镜像、卷、1Panel 备份与升级残留、journal、snap 已清理；磁盘从 36G 降到 3.2G，内存占用 807Mi
- 1Panel 已停用（保留安装，可 `systemctl enable --now 1panel-core 1panel-agent` 恢复）
- 已装 `gh 2.45.0` 和 `cloudflared 2026.12.2`
- 网络：`networkingMode=mirrored` + `autoProxy=true`，代理自动继承 Windows `127.0.0.1:7890`

## 1. GitHub：已上线（2026-12-25）

- 账号 `luvYF`，`gh` 已通过 token 登录（凭据在 `~/.config/gh/hosts.yml`，600）
- 仓库 `https://github.com/luvYF/wsl-cloud-config`（PUBLIC，默认分支 `main`；GitHub Free 私有仓不支持 Pages，故改公开）
- Pages 已发布：`https://luvyf.github.io/wsl-cloud-config/`
- `git push` 前需 `gh auth setup-git`（已配好 credential helper）

把 `config/` 下两个文件放回原位（仅在新装 WSL 时）：

```bash
cp config/.wslconfig "$USERPROFILE/.wslconfig"   # 在 Windows PowerShell 执行
sudo cp config/wsl.conf /etc/wsl.conf            # 在 WSL 执行
```

`.github/workflows/pages.yml` 会把 `docs/index.html` 发布到 GitHub Pages，用于替代原来本地 `xhs-dash` 那类静态看板；定时逻辑用 `schedule.yml` 模板（GitHub Actions 最短 5 分钟，比原来 10 分钟 cron 更密）。

## 2. Cloudflare：Tunnel + Access（免开放入站端口）

**结论：本机出口 IP 上 Cloudflare 绕不开绑卡**（Zero Trust 首次开通要求支付信息，Quick Tunnel 返回 429），不再作为方案。脚本保留作参考，需自建时使用：

```bash
CF_ACCOUNT_ID=<account_id> CF_API_TOKEN=<token> CF_ZONE_ID=<zone_id> \
  CF_HOSTNAME=wsl.example.com LOCAL_SERVICE=http://127.0.0.1:8080 \
  bash scripts/setup-cf-tunnel.sh
```

API Token 权限：`Account → Cloudflare Tunnel: Edit` + `Zone → DNS: Edit`。脚本完成建隧道、配 ingress、建代理 CNAME、安装 systemd 服务并回读连接状态。仅验令牌用 `CF_API_TOKEN=<token> bash scripts/setup-cf-tunnel.sh --check`。

免账号 Quick Tunnel（`cloudflared tunnel --url ...`）在本机出口 IP 上实测 `provisioning failed with status 429`，暂不可用。

上方旧方式的手动令牌安装保留作参考：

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

## 2b. 实际采用的零卡云端方案：GitHub Actions + Pages

- `schedule.yml`：每 10 分钟在 GitHub 托管的 runner 上跑 `scripts/collect.py`，把结果写回 `docs/status.json` 与 `docs/index.html`，Pages 自动更新；WSL 常驻内存 0。
- 需要登录态的采集：在仓库 Settings → Secrets and variables → Actions 配 `COLLECT_URL` 与 `COOKIES_JSON`（Playwright cookie 列表），工作流自动启用 Chrome + `scripts/collect_browser.py`，结果写 `docs/collected.json`。全程不占本机内存。
- 目标地址可用仓库 Variables 的 `TARGET_URL` 覆盖，默认 `https://luvyf.github.io/wsl-cloud-config/`。

## 3. 回滚 1Panel（如需）

```bash
sudo systemctl enable --now 1panel-core 1panel-agent
```
