# VehicleName 官网维护

[文档索引](README.md) · [开发指南](DEVELOPMENT.md)

## 源码与发布产物

- 官网源码：[`website/`](../website/)，包含页面、推广脚本、robots 与 sitemap。
- 公开地址：https://ixiehao.github.io/VehicleName/
- 完整数据：`vehicle-names-database/dist/vehicle-names-database.json`。
- 预览生成器：`vehicle-names-database/scripts/build_pages_preview.py`。
- 语言页与 Markdown 生成器：[`scripts/build_pages_languages.py`](../scripts/build_pages_languages.py)，在发布目录生成 `en.html`、`zh-CN.html`、`zh-TW.html`、`ja.html` 与同名 `.md` 镜像，从 `promotion.js` 读取各语言元数据，并同步 `hreflang`、canonical、Markdown 声明与语言导航的 `aria-current`。
- Search 与 AI 检索入口：[`website/llms.txt`](../website/llms.txt) 指向四语 `.md` 镜像；robots 放行常规与 AI 搜索抓取，sitemap 列出四语 `.html` 地址及其 `hreflang` 互指。
- 部署工作流：[`deploy-pages.yml`](../.github/workflows/deploy-pages.yml)。

`docs/` 仅放维护文档。权威数据与生成数据保留原位置，部署时组合到临时 `_site/`，不在 `website/` 复制一份手工维护的数据。

## 图片与社交分享卡

- README 横幅使用 [`website/assets/vehicle-name-banner.webp`](../website/assets/vehicle-name-banner.webp)：1280 × 640，适合 GitHub README 的响应式展示。该图为文字型插画，使用高质量 WebP；原始 JPEG 继续保留在 `vehicle-names-database/assets/`，供已有外部链接兼容使用。
- 官网不在首屏插入装饰性位图，避免增加目录检索页面的关键渲染请求。图标继续复用本地 SVG sprite；新增正文图片时，首屏图声明宽高并按需设置 `fetchpriority="high"`，首屏外图片使用 `loading="lazy"` 与 `decoding="async"`。
- 分享卡使用 [`website/assets/vehicle-name-social.png`](../website/assets/vehicle-name-social.png)：1200 × 630 PNG。它是跨四种界面语言均适用的多语言资料库卡片；`index.html` 通过绝对 HTTPS 地址声明 Open Graph 和 X 标签、MIME、尺寸与替代文字。
- 发布后从公开 Pages 回读 README 横幅、分享卡和各语言页面的图片状态、MIME、尺寸与标签。图片体积与验证结果记录在当次交付说明中。

## 本地预览

[`scripts/maintain.py`](../scripts/maintain.py) 提供本地与 Pages CI 共用的组合构建入口（Python 3.11、Node.js）：

```sh
python3 scripts/maintain.py build-site
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

`build-site` 校验源数据、检查 dist/ 同步及两个 JavaScript 文件的语法，在临时目录组装网站，成功后替换可再生成的 `_site/`。构建失败会保留原预览目录。

对应的独立生成命令如下，仍可用于逐步排查。先按[开发指南](DEVELOPMENT.md)确认生成数据存在并与源数据一致：

```sh
mkdir -p _site/data
cp -R website/. _site/
cp vehicle-names-database/dist/vehicle-names-database.json _site/data/vehicle-names-database.json
python3 vehicle-names-database/scripts/build_pages_preview.py vehicle-names-database/dist/vehicle-names-database.json _site/data/vehicle-names-preview.json
python3 scripts/build_pages_languages.py _site
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

打开 <http://127.0.0.1:8000/>。`_site/` 是可再生成的本地产物，不提交。直接服务 `website/` 时可能缺少本地数据；不能只依赖远程回退判断预览成功；`website/` 里没有生成的语言页，缺了 `scripts/build_pages_languages.py _site` 会看不到 `/en.html` 等地址。复用预览目录前检查其中是否有旧页面遗留。

静态语言页：`/en.html`、`/zh-CN.html`、`/zh-TW.html`、`/ja.html` 由生成器写入 `_site/`；根 `index.html` 的 canonical 指向 `/zh-CN.html`，旧 `?lang=` 链接在浏览器中跳转到对应 `.html`，静态托管无法向不执行脚本的抓取器为同一查询地址提供不同元数据。

## 验证

```sh
node --check website/app.js
node --check website/promotion.js
git diff --check
```

检查英语、简体中文、繁体中文、日语，品牌筛选、搜索、状态、清空条件和窄屏。确认预览 JSON 与完整 JSON 均返回成功，并抽查实际数据。站内脚本有内联部分，需同时检查页面浏览器控制台。

## 发布

Pages 使用 **GitHub Actions**。工作流监听官网、数据源、分发数据、生成与维护脚本和自身配置；verify 作业使用组合构建入口并上传 `_site/`，deploy 作业直接发布该已验证产物。公开地址不增加 `website/`。

发布后的 `readback` 作业使用 verify 阶段记录的文件 SHA-256，逐一检查正式站所有构建文件及站点根地址，HTTP 200 且内容一致才通过。暂时获取不到或内容过期的文件会有限重试；失败时可在站点同步后单独重跑 readback 作业。

在干净检出中也可执行同一回读（依赖 `curl`，临时生成并验证网站，再通过 HTTPS 回读正式官网；现有 `_site/` 目录不受影响）：

```sh
python3 scripts/maintain.py readback
```

取得发布授权后推送；部署完成再回读官网、语言与搜索功能、数据请求、robots 和 sitemap。源码移动不需要重发数据库版本或更改数据许可。
