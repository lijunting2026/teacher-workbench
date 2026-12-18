# 教师工作台：提交并推送到 GitHub
$ErrorActionPreference = 'Continue'
$repo = 'D:\我的资料库\Documents\教师工作台'
Set-Location $repo

Write-Host '=== 教师工作台 · 备份到 GitHub ==='
Write-Host ''

if (-not (Test-Path '.git')) {
    Write-Host '错误：没有找到 git 仓库' -ForegroundColor Red
    exit 1
}

$branch = (git symbolic-ref --short HEAD) 2>$null
if ([string]::IsNullOrWhiteSpace($branch)) { $branch = "main" }
Write-Host "当前分支：$branch"

Write-Host '[1/3] 暂存改动...'
$paths = @('.gitignore', 'AGENTS.md', 'PROJECT-BRIEF.md', 'README.md', 'docs', 'demo', 'scripts', 'backend', 'frontend')
$existing = $paths | Where-Object { Test-Path $_ }
git add -- @existing
$files = @(git diff --cached --name-only)
Write-Host "  本次变更文件数：$($files.Count)"

Write-Host '[2/3] 提交...'
if ($files.Count -gt 0) {
    $msg = '备份：' + (Get-Date -Format 'yyyy-MM-dd HH:mm') + ' 更新文档与原型'
    git commit -m $msg
} else {
    Write-Host '  没有新改动，跳过提交'
}

Write-Host '[3/3] 推送...'
git push -u origin $branch
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-Host ''
    Write-Host '  SSH 方式失败，改用 GitHub 账号登录方式重试...' -ForegroundColor Yellow
    git remote set-url origin https://github.com/lijunting2026/teacher-workbench.git
    git push -u origin $branch
    $code = $LASTEXITCODE
}

if ($code -eq 0) {
    Write-Host ''
    Write-Host '推送成功' -ForegroundColor Green
} else {
    Write-Host ''
    Write-Host '推送失败。常见原因：没联网、没登录 GitHub、仓库还没创建或不是私有。' -ForegroundColor Red
}
