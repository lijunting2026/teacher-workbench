# 教师工作台

> 面向教师个人的本地优先专业工作空间。  
> 核心能力：日程待办、课表、备课、作业与学情、成长档案、教育活动佐证、按需申报提醒、申报材料包编排、班级座位表、班主任工作、知识库与可选 AI。

## 当前阶段

- 开发状态：v1 已启动，S1「骨架与登录」已通过测试、迁移、构建与双分辨率验收，待你验收
- 正式工程：`backend/`（FastAPI + SQLite + Alembic）与 `frontend/`（Vue 3 + TypeScript + Pinia + Vue Router + Naive UI）
- 阶段：框架设计与可交互原型
- 原型：登录页 `demo/login.html`；桌面可视化主页 `demo/desk/index.html`；工作台 `demo/index.html`
- 原型状态：7 个一级工作台；登录后默认进入桌面可视化主页（可跳过），支持实物版/漫画版与整理桌面
- 视觉状态：工作台视觉基线为「晨光精修」A 版，登录页与首页接入本地品牌视频；预览见 `demo/preview-2026-12-07/`
- 设计文档：`docs/`
- 样例：已收集班级课表、教师课表、学生名册/成绩表、职称评审条件
- 竞品分析：已分析 cnxhy.top，采纳项见 `docs/11-竞品分析与采纳清单.md`
- 新对话交接总览：`PROJECT-BRIEF.md`
- 独立项目目录：`D:\我的资料库\Documents\教师工作台`
- 原目录 `D:\我的资料库\Documents\ChatGPT\教学辅助管理系统运维与功能升级\teacher-workbench` 仅作为迁移备份保留，不再继续开发

> 在 Codex 桌面端使用「打开文件夹 / 添加项目」选择上述独立项目目录，即可把本项目加入项目列表。当前目录已初始化 Git（main 分支），并推送到 GitHub 私有仓库 `lijunting2026/teacher-workbench`。

- GitHub 仓库：<https://github.com/lijunting2026/teacher-workbench>（私有）
- 克隆方式与手提电脑配置见 `docs/10-跨设备开发与代码同步.md`。

## 项目定位

- 单教师、个人电脑本地部署
- Windows 优先，FastAPI + Vue 为后续技术方向
- 原始证书、照片、申报材料默认只存本地
- 远程访问通过 Tailscale 等私有网络，不暴露公网端口
- 班级、作业、考试为可选本地模块，不依赖学校共享数据
- AI 为可选云端能力，默认关闭，由教师自行填写个人 API
- 全校版只预留底座，不在第一版实现

## 第一版范围

- 今日工作台（日程、待办提醒、备忘录、按需申报提醒）
- 教学工作（任教班级、学生名单、任课关系、个人 / 班级 / 年级一周课表，含早测与晚修）
- 备课中心、学期计划、教学教研与资源库
- 轻量作业中心、题库、随堂测验、成绩分析、错题本与学情报告（M1.8；不单独做课堂互动模块）
- 成长档案
- 教育活动与图片
- 申报材料包编排器
- 工作经历与个人简介
- 班主任模块
- 可视化座位表、A4 纵向/横向打印与学生档案抽屉
- 三套界面风格与深色 / 浅色切换
- 知识库与 IMA 适配预留
- 系统设置、备份、远程访问、AI 配置

## v1 本地开发启动

首次启动按下面三步；完整说明与接口清单见 `backend/README.md`。

```bat
rem 第 1 步：后端依赖、数据库与默认账号
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m app.cli init

rem 第 2 步：启动后端（127.0.0.1:8010）
.venv\Scripts\python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8010

rem 第 3 步：新终端启动前端（127.0.0.1:5173）
cd frontend
npm install
npm run dev
```

默认账号 `teacher`，初始密码 `teacher123`；首次登录后请在「设置」修改密码。登录后进入「今日」，7 个一级工作台可直接切换，刷新保持登录。


## 快速预览原型

- 登录页：`demo/login.html`
- 桌面可视化主页：`demo/desk/index.html`（实物版默认，`?style=comic` 预览漫画版，`?weather=night` 预览夜景）
- 工作台：`demo/index.html`

直接打开：

```text
demo/index.html
```

或在本目录启动静态服务：

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory demo
```

然后访问 `http://127.0.0.1:8765/login.html` 或 `http://127.0.0.1:8765/desk/index.html`。

## 目录结构

```text
教师工作台/
├─ README.md
├─ AGENTS.md
├─ backend/            # FastAPI + SQLite + Alembic（S1 骨架）
│  ├─ app/
│  ├─ alembic/
│  └─ tests/
├─ frontend/           # Vue 3 + TypeScript 正式前端
│  ├─ src/
│  └─ public/assets/
├─ docs/
│  ├─ 00-决策记录.md
│  ├─ 01-总体设计.md
│  ├─ 02-数据模型.md
│  ├─ 03-开发路线图.md
│  ├─ 04-原型说明.md
│  ├─ 05-API与AI接入.md
│  ├─ 06-班级座位表、可视化与界面风格.md
│  ├─ 07-项目独立与迁移说明.md
│  ├─ 08-课程表设计.md
│  ├─ 09-样例文件分析.md
│  ├─ 10-跨设备开发与代码同步.md
│  ├─ 11-竞品分析与采纳清单.md
│  ├─ 13-贴心助手设计.md
│  ├─ 14-功能基线-v1.md
│  ├─ 15-AI开发团队协作规则.md
│  ├─ 16-v1任务板.md
│  └─ 17-教学评价闭环优化方向.md
└─ demo/
   ├─ index.html
   ├─ login.html
   ├─ login.css
   ├─ login.js
   ├─ styles.css
   ├─ app.js
   ├─ desk/
   │  ├─ index.html
   │  ├─ desk.css
   │  ├─ desk.js
   │  └─ assets/（real 实物版、comic 漫画版）
   └─ assets/
      ├─ brand-ambient.mp4
      └─ brand-ambient-poster.jpg
```

## 开发原则

1. 先定框架和数据模型，再写业务代码
2. 先做可交互原型，再进入 Vue 正式开发
3. 原型与文档保持同步，重要取舍写入决策记录
4. 所有个人数据默认私有
5. AI 不是硬依赖，关闭后系统仍完整可用
6. 旧教学模块不重写，作为可选本地插件接入

## 原型截图

![登录页](./demo/preview-2026-12-07/login.png)

![全页视觉总览](./demo/preview-2026-12-07/contact.png)

![今日工作台](./demo/preview-2026-12-07/today.png)

![移动端登录页](./demo/preview-2026-12-07/mobile-login.png)

![移动端今日工作台](./demo/preview-2026-12-07/mobile-today.png)

![学生名册](./demo/preview-2026-12-07/roster.png)

![个人一周课表](./demo/preview-2026-12-07/teaching.png)

![班级一周课表](./demo/preview-2026-12-07/timetable-class.png)

![年级课表](./demo/preview-2026-12-07/timetable-grade.png)

![备课中心](./demo/preview-2026-12-07/lesson.png)

![考试与学情](./demo/preview-2026-12-07/exams.png)

![班级座位表](./demo/preview-2026-12-07/classwork.png)

![座位表 A4 横向打印预览](./demo/preview-2026-12-07/seat-print-preview-landscape.png)

![座位表 A4 纵向打印预览](./demo/preview-2026-12-07/seat-print-preview-portrait.png)

![座位表课堂投屏](./demo/preview-2026-12-07/seat-projection.png)

![材料包编排器](./demo/preview-2026-12-07/application.png)

![AI 设置](./demo/preview-2026-12-07/settings.png)
验收脚本：前后端启动后执行 `node scripts/ui-smoke.mjs`，自动检查登录、刷新保持、7 个一级菜单与侧栏收起，并输出截图到 `demo/preview-2026-12-20/`。

