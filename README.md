# FreeAI 公益站（公益 / 中转 API 导航）

**线上站点：** [https://freeai.weibreeze.com/](https://freeai.weibreeze.com/)  
**GitHub Pages 镜像：** [https://xwf8188.github.io/free-ai-hub/](https://xwf8188.github.io/free-ai-hub/)  
**最新版本：** [GitHub Releases](https://github.com/XWF8188/free-ai-hub/releases/latest)

独立整理**提供 API 接口**的社区公益站与第三方中转站，覆盖国内与海外，静态部署到 GitHub Pages。参考站只用于观察信息架构，目录不是从其导出；各条来自多份公开清单交叉整理，并对首页与 API 端点做了可达性探测。

**不收录官方平台、闭源 SaaS 或与 API 无关的工具。**

## 当前数据

- 68 个第三方站点：36 个社区公益站、32 个中转站。
- 国内 65 个，海外 3 个（AI Horde、OpenRouter 免费模型、Kilo Gateway）。
- 每条展示：站点入口、类型、地区、模型标签、免费额度说明、注册门槛、API Base、最近探测状态与来源链接。
- 仅保留能提供 API 的站点；官方 AI 服务已全部移除。

## 功能

- 搜索站点、模型、域名或 API 地址；按公益/中转、国内/海外、模型标签筛选。
- 收藏保存在浏览器 localStorage，不上传。
- 支持日间、夜间、跟随系统三种显示模式，选择保存在本机。
- 站点卡片支持语音朗读，点击 🔊 可朗读站点名称、免费说明与简介。
- API 状态分三类：公开可读、需 API Key、路径待确认/不可达。
- 每周 GitHub Actions 自动探测 `/v1/models` 并提交状态变化；另保留 Pages 部署工作流。

## 本地预览

```sh
GITHUB_OWNER=你的GitHub用户名 python3 scripts/build_site.py
cd _site && python3 -m http.server 8080
```

打开 `http://localhost:8080`。构建脚本会把页面里的 `__GITHUB_OWNER__` 替换为仓库用户名；不要直接 `file://` 打开，否则浏览器可能阻止 `data.json`。

## GitHub Pages 部署

1. 推送项目到目标仓库的 `main` 分支。
2. 仓库 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。
3. `.github/workflows/pages.yml` 使用 `github.repository_owner` 构建并发布；仓库改名或迁移账号无需改页面源码。

页面中的 GitHub 链接使用 `__GITHUB_OWNER__` 占位符，构建时才注入实际用户名；静态页面运行时无法读取 shell 环境变量。

## 添加或修正站点

编辑 `data.json` 的 `sites` 数组。仅接受第三方公益站/中转站，且必须提供 API：

```json
{
  "id": "unique-id",
  "name": "站点名称",
  "url": "https://站点入口/",
  "sourceLink": "https://来源清单或站点公告/",
  "type": "公益",
  "category": "API",
  "region": "国内",
  "models": ["Claude", "GPT"],
  "freeQuota": "免费额度、签到、注册赠送等；不确定就写以站内公告为准",
  "threshold": "注册 / 邀请 / LinuxDo 等门槛",
  "description": "简短客观描述",
  "apiBase": "https://站点域名/v1",
  "apiStatus": 401,
  "apiNote": "接口存在，需要 API Key",
  "apiChecked": "YYYY-MM-DD",
  "source": "公开清单整理",
  "votes": {}
}
```

`type` 使用 `公益` 或 `中转`；`region` 使用 `国内` 或 `国外`。不要收录没有 API 的聊天页、官方平台、纯付费且无免费额度的服务，或与公益/中转无关的工具。提交前去掉邀请和跟踪参数，并确认 URL 可访问。

## 版本与发布

- `VERSION` 是版本号唯一来源，格式 `X.Y.Z`；页面页脚由构建脚本注入。
- 每次收集到**新的有效站点**并更新 `data.json` 后，必须发布新版本：

```sh
python3 scripts/release.py patch --notes "新增 N 个有效 API 站点：..."
```

- 该脚本会：提升版本号、更新 `CHANGELOG.md`、构建校验、提交、打 `vX.Y.Z` tag、推送并创建 GitHub Release。
- 只做 API 状态复查、没有新增有效站点时，不提升版本。
- 功能或目录结构有较大变化时用 `minor`；首次发布可用 `--current` 给当前版本打 tag。

## 多源发现

每周任务会先运行发现脚本，再人工复核候选：

```sh
python3 scripts/discover.py --days 7 --max-repos 30 --max-candidates 80
```

它会扫描：

- GitHub 最近 7 天有 push 的公开清单仓库，读取 README 与 `data/sites.json`
- `sources/telegram_channels.txt` 中的 Telegram 公开频道（`t.me/s` 预览）
- `sources/seed_urls.txt` 中的公开清单仓库
- 候选首页与 `/v1/models` 可达性

结果写入 `research/candidates.json`，只作为候选池，不会自动修改 `data.json`。

## 追新与失效处理

`scripts/check_apis.py` 会并发请求每个 `apiBase + /models`：

- 200：接口公开可读；
- 401/403：接口存在，但需要 Key；
- 404：模型列表路径未确认；
- 0：当前无法连接。

`.github/workflows/refresh.yml` 每周一运行并提交变化。若站点长期不可达或免费政策取消，请提 Issue 或 PR 移除。

## 安全与免责声明

公益站和中转站由个人或社区运营，不是官方服务。免费额度可能随时限流、降级、停服或改为付费；API 可连通不代表模型质量、数据安全或持续可用。不要提交隐私、生产密钥或敏感业务数据，不要因“免费额度”充值。本站不托管模型、不代理请求、不提供账号，也不对第三方站点作安全审计或服务背书。

## 许可证

代码采用 MIT License。站点名称、模型标识及各自内容归对应权利人；收录仅作信息导航。
