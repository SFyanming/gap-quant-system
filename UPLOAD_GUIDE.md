# 上传与更新指南

仓库：`https://github.com/SFYanming/gap-quant-system`（公开仓库）

## 一、首次上传（仓库已建好）

仓库已经建好（空仓库），本地代码也已提交。只需在终端运行一次一键推送脚本：

1. 打开「访达」，进入本仓库目录，找到 `一键推送.command`（如果看到的是 `.command` 后缀文件）。
2. **双击**它（或拖进「终端」窗口后回车）。
3. 提示 `请输入 GitHub Token` 时，粘贴你的 Personal Access Token 后回车。
   - 输入时屏幕**不显示任何字符**，这是正常的，输完直接回车。
   - Token 以 `ghp_` 开头，在 GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic) 生成，勾选 `repo` 权限。
4. 看到 `✅ 推送成功` 即完成，去仓库页面刷新即可看到全部代码。

> Token 只用于这一次推送，**不会**保存到任何文件、配置或屏幕截图里。

## 二、日常更新（以后代码改了）

重复第一步：双击 `一键推送.command` → 粘贴 Token → 回车。脚本会自动检测改动、提交、推送。没有改动时会提示跳过。

## 三、命令行方式（可选，熟悉终端可用）

```bash
cd <本仓库目录>
git add -A
git commit -m "update: 说明"
git push https://SFYanming:<你的Token>@github.com/SFYanming/gap-quant-system.git main
```

注意：推送 URL 里带 Token 仅用于本次，不要把它写进 `.git/config`（不要用 `-u`）。

## 四、公开仓库安全须知

- 本仓库为**公开仓库**，源码对所有人可见；真实密钥、学员令牌、服务器私钥**永不入库**。
- 已被 `.gitignore` 排除：`cohorts.json`（学员令牌）、`.env`/`*.env`、`history_cache/`、虚拟环境、备份文件。
- 数据源均为公开接口（腾讯 / 新浪 / 东方财富），无私密 API Key；东方财富搜索 token 是公开 web token，可通过环境变量 `EASTMONEY_SEARCH_TOKEN` 覆盖。
- 若某次 Token 不小心出现在截图或对话里，立即去 GitHub Settings → Tokens 点 **Revoke** 撤销并重建。

## 五、验证推送是否干净

推送成功后，在终端运行：

```bash
cd <本仓库目录>
grep -c 'ghp_' .git/config     # 应为 0
git config branch.main.remote  # 应为 origin
```
