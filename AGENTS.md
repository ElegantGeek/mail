# 项目开发规范 — Flectar Mail Android MCP fork

- 项目：Flectar Mail Android MCP fork（ElegantGeek/mail，fork 自 flectar/mail）｜只给 Android 端增加 EGM Streamable HTTP MCP｜平台 Android（上游另含 Windows/macOS/Linux/iOS）
- 已启用 skill：
  | skill | 负责面 |
  |---|---|
  | egm | EGM 0.6.0 MCP 服务端 SDK（Rust EgmServerBuilder / Streamable HTTP / Bearer / 127.0.0.1 / 接入提示词 / 端口档案） |
  | egr | GitHub 发布流程（README / RELEASE.md / Release；本轮未发版） |
  | egabout | 引用清单与关于页 / 致谢文案核对 |
  | egk | Android 后台保活（遗留，待下一阶段接入） |
- 约定：
  - 版本口径：最新版（以环境 skill 根当前版本为准，不写死版本号）
  - 构建验证命令与环境：`cargo check --manifest-path platform/android/Cargo.toml --target aarch64-linux-android --lib`；APK：`scripts/build-android-libraries.sh` + `platform/android/gradle/gradlew :app:assembleRelease`；`ANDROID_HOME=$HOME/Android/Sdk`，NDK r30（`ANDROID_NDK_ROOT=$HOME/Android/Sdk/ndk/30.0.16248370`），JDK 17（`JAVA_HOME=$HOME/jdk-17.0.13+11`）
  - 目录禁区 / 用户约束：只动 Android 相关（不改桌面端 MCP 行为）；token 不写死、不进日志；不改上游品牌 / 商标
  - 基线：fork of flectar/mail @418221b8e，分支 android-mcp
  - 开发文档：docs/开发文档.md
- 偏差审计：egm 端口档案已按 port=0 动态端口登记；egr 未发版（待用户确认）；egabout 引用清单已落；egk 未接入（列入遗留）
- 待验证 / 遗留：真机 EGM MCP initialize / tools/list / 工具调用待实测；多 IPv4（LAN/VPN）地址选择 UI；EGK 保活；egr Release
- 引用清单（关于页展示）：
  | 名称（项目 / 组件） | 一句说明（版本可写实际使用版本或最新版） |
  |---|---|
  | Flectar Mail（上游） | 本地优先纯 Rust 邮件客户端（flectar/mail，fork 源） |
  | EGM（egm-core v0.6.0） | Elegant Geek MCP Server SDK，为 Android 端提供 Streamable HTTP MCP |
  | Slint | Rust 原生 UI 框架 |
  | Blitz | Rust HTML/CSS 渲染器（邮件正文渲染） |
  | rmcp | 官方 Rust MCP SDK（桌面 stdio bridge / OpenHarmony HTTP） |
  | async-imap | Rust IMAP 客户端库 |
  | rusqlite | SQLite Rust 绑定（本地存储） |
  | tokio | 异步运行时 |
  | chrono | 日期时间库 |
