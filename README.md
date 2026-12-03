# 教师工作台

> 面向教师个人的本地优先专业工作空间。  
> 核心能力：日程待办、教学工作与一周课表、成长档案、教育活动佐证、按需申报提醒、申报材料包编排、班级座位表、班主任工作、知识库与可选 AI。

## 当前阶段

- 阶段：框架设计与可交互原型
- 原型：`demo/index.html`
- 设计文档：`docs/`
- 样例：已收集班级课表、教师课表、学生名册/成绩表、职称评审条件
- 新对话交接总览：`PROJECT-BRIEF.md`
- 独立项目目录：`D:\我的资料库\Documents\教师工作台`
- 原目录 `D:\我的资料库\Documents\ChatGPT\教学辅助管理系统运维与功能升级\teacher-workbench` 仅作为迁移备份保留，不再继续开发

> 在 Codex 桌面端使用「打开文件夹 / 添加项目」选择上述独立项目目录，即可把本项目加入项目列表。当前目录已初始化 Git（main 分支），GitHub 远程仓库待创建并推送。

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
- 成长档案
- 教育活动与图片
- 申报材料包编排器
- 工作经历与个人简介
- 班主任模块
- 可视化座位表与学生档案抽屉
- 三套界面风格与深色 / 浅色切换
- 知识库与 IMA 适配预留
- 系统设置、备份、远程访问、AI 配置

## 快速预览原型

直接打开：

```text
demo/index.html
```

或在本目录启动静态服务：

```powershell
python -m http.server 4173 --directory demo
```

然后访问 `http://127.0.0.1:4173`。

## 目录结构

```text
教师工作台/
├─ README.md
├─ AGENTS.md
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
│  └─ 10-跨设备开发与代码同步.md
└─ demo/
   ├─ index.html
   ├─ styles.css
   └─ app.js
```

## 开发原则

1. 先定框架和数据模型，再写业务代码
2. 先做可交互原型，再进入 Vue 正式开发
3. 原型与文档保持同步，重要取舍写入决策记录
4. 所有个人数据默认私有
5. AI 不是硬依赖，关闭后系统仍完整可用
6. 旧教学模块不重写，作为可选本地插件接入

## 原型截图

![今日工作台](./demo/preview-today.png)

![申报提醒与材料缺口](./demo/preview-application-reminder.png)

![教学工作与班级名单](./demo/preview-teaching.png)

![个人一周课表](./demo/preview-timetable-personal.png)

![班级一周课表](./demo/preview-timetable-class.png)

![年级课表](./demo/preview-timetable-grade.png)

![班级座位表](./demo/preview-classwork.png)

![学生档案与表现图表](./demo/preview-student-profile.png)

![班级数据图表方案](./demo/preview-chart-guide.png)

![界面风格实验台](./demo/preview-theme-studio.png)

![材料包编排器](./demo/preview-application.png)

![AI 设置](./demo/preview-settings.png)

![悬浮侧栏](./demo/preview-sidebar-floating.png)

![侧栏收起后的贴边菜单](./demo/preview-sidebar-collapsed.png)

![手机端浮动抽屉](./demo/preview-sidebar-mobile.png)
