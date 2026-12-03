# 12 · GitHub 私有仓库与首次推送

> 面向第一次使用 GitHub 的教师用户。按顺序操作即可，不需要理解 Git 的全部概念。

## 1. 当前状态（2026-12-03）

| 项目 | 当前值 |
|---|---|
| 本地目录 | `D:\我的资料库\Documents\教师工作台` |
| 当前分支 | `main` |
| 本地提交 | 3 个 |
| 远程仓库 | 尚未配置 |
| 提交作者 | 占位身份 `Teacher-Workbench <teacher-workbench@users.noreply.github.com>` |

推送前建议先完成两件事：

1. 把提交身份改成你的 GitHub 用户名和 noreply 邮箱。
2. 把前 3 个提交的作者统一成你的身份（可选，但推荐；仓库还没推送，改了没有风险）。

## 2. 准备清单

- 一个 GitHub 账号（没有就先去 https://github.com 注册）。
- 本机已安装 Git（当前电脑已经安装）。
- 建议仓库名：`teacher-workbench`。
- 仓库类型必须选 **Private（私有）**。

## 3. 第一步：创建私有仓库

1. 浏览器打开 https://github.com/new 。
2. `Repository name` 填 `teacher-workbench`。
3. `Description` 可填：教师个人工作台原型与后续开发。
4. 选择 **Private**。
5. **不要勾选** `Add a README file`、`Add .gitignore`、`Choose a license`。
6. 点击 `Create repository`。
7. 复制页面上的仓库地址，形如：

```text
https://github.com/你的用户名/teacher-workbench.git
```

> 为什么不要勾选 README：本地已经有提交，空仓库首次推送最省事，不会出现“远程和本地历史不一致”。

## 4. 第二步：拿到 GitHub noreply 邮箱

1. 登录 GitHub，点右上角头像。
2. 进入 `Settings`。
3. 左侧选择 `Emails`。
4. 勾选 `Keep my email addresses private`。
5. 复制形如下面的地址：

```text
12345678+你的用户名@users.noreply.github.com
```

这个地址用于 Git 提交，不会暴露你的真实邮箱。

## 5. 第三步：设置本机提交身份

在项目目录打开终端，执行：

```powershell
cd "D:\我的资料库\Documents\教师工作台"
git config user.name "你的GitHub用户名"
git config user.email "12345678+你的用户名@users.noreply.github.com"
```

检查：

```powershell
git config user.name
git config user.email
```

如果希望所有项目都用这个身份，可以把 `--global` 加到 `git config` 后面。

## 6. 第四步（推荐）：统一前 3 个提交的作者

当前 3 个提交的作者是占位身份。因为还没有推送，最安全的做法是现在统一：

> 注意：当前工作区还有未提交的原型改动。直接执行下面的 `rebase` 会因工作区不干净而中止。请先完成第 9 节的 `git add` 和 `git commit`，再回到本节执行；也可以直接跳过本节，不影响后续使用。

```powershell
git rebase --root --exec "git commit --amend --no-edit --reset-author"
```

完成后检查：

```powershell
git log --format="%h %an <%ae> %s" -3
```

应看到你的用户名和 noreply 邮箱。

> 如果你不想改写历史，也可以跳过这一步；后续新提交仍会使用正确身份。

## 7. 第五步：添加远程仓库

```powershell
git remote add origin https://github.com/你的用户名/teacher-workbench.git
```

检查：

```powershell
git remote -v
```

如果提示 `remote origin already exists`，改用：

```powershell
git remote set-url origin https://github.com/你的用户名/teacher-workbench.git
```

## 8. 第六步：首次推送与认证

### 方式 A：HTTPS + Git Credential Manager（推荐）

直接推送：

```powershell
git push -u origin main
```

第一次通常会弹出浏览器登录 GitHub。登录并授权后，Windows 会记住凭据，以后不用重复输入。

如果没有弹窗，可以设置凭据管理器：

```powershell
git config --global credential.helper manager
```

### 方式 B：Personal Access Token（如果要求输入密码）

GitHub 不接受账号密码。需要创建 Token：

1. GitHub 头像 → `Settings`。
2. 左侧最下方 `Developer settings`。
3. `Personal access tokens` → `Tokens (classic)`。
4. `Generate new token (classic)`。
5. 勾选 `repo` 权限，设置有效期。
6. 生成后复制 Token。
7. 推送时用户名填 GitHub 用户名，密码粘贴 Token。

> Token 只保存在 Windows 凭据管理器，不要写进项目文件，不要发给别人。

### 方式 C：SSH（可选，熟练后使用）

```powershell
ssh-keygen -t ed25519 -C "你的noreply邮箱"
```

把 `C:\Users\你的用户名\.ssh\id_ed25519.pub` 的内容添加到 GitHub → `Settings` → `SSH and GPG keys`。然后：

```powershell
ssh -T git@github.com
git remote set-url origin git@github.com:你的用户名/teacher-workbench.git
```

## 9. 第七步：提交并推送当前改动

当前工作区有原型、文档和新截图未提交。先确认没有学生数据、密钥或备份：

```powershell
git status
```

`.gitignore` 已经排除 `data/`、`backups/`、`secrets/`、`*.db`、`.env` 等敏感内容。确认后执行：

```powershell
git add .
git commit -m "feat: 完成原型可读性、座位表 A4 打印与投屏"
git push -u origin main
```

## 10. 第八步：在 GitHub 上验证

1. 刷新仓库页面。
2. 应能看到 `README.md`、`docs/`、`demo/`。
3. 打开 `demo/preview-2026-12-03/today.png`，确认新截图已上传。
4. 确认仓库显示 `Private`。
5. 确认没有 `data/`、`backups/`、`secrets/`、`.env`。

## 11. 手提电脑继续开发

在新电脑安装 Git 后：

```powershell
cd "D:\我的资料库\Documents"
git clone https://github.com/你的用户名/teacher-workbench.git 教师工作台
cd "教师工作台"
```

然后按项目需要安装 Node.js / Python。学生数据、证书、备份不要通过 Git 同步；需要时用 Tailscale 访问台式机，或使用应用内导出/导入。

## 12. 日常同步流程

开始工作前：

```powershell
git pull --rebase
```

完成一段工作后：

```powershell
git status
git add .
git commit -m "说明这次改了什么"
git push
```

## 13. 常见问题

| 现象 | 处理 |
|---|---|
| `remote origin already exists` | `git remote set-url origin 新地址` |
| 推送要求输入密码 | 用 Personal Access Token，不要用账号密码 |
| `failed to push some refs` | 先 `git pull --rebase origin main`，再推送 |
| 中文文件名显示为转义 | `git config --global core.quotepath false` |
| 不确定改了什么 | 先 `git status` 和 `git diff`，不要直接 `git add .` |

## 14. 安全边界

- 仓库必须是 Private。
- 不提交学生姓名、成绩、照片、证书原件、备份、数据库、API Key。
- Token 和 SSH 私钥只保存在本机凭据/密钥目录。
- 推送前先看一遍 `git status`。

---

完成后，把以下三项信息发给开发协作者即可继续配置：

1. GitHub 用户名
2. noreply 邮箱
3. 私有仓库地址
