# lingna-cli

一个用于远程运维 **NapCat / QQ 机器人服务** 的 Python CLI。通过 SSH 管理云服务器上的 NapCat、桥接服务与 systemd 单元，适合「QQ 机器人 24/7 跑在云上、本地只做运维」的部署形态。

## 特性

- **默认只读**：所有变更类操作必须显式加 `--apply`，否则只打印 dry-run 计划
- **凭据零硬编码**：服务器地址、密码、token 全部从环境变量读取，不写进代码和日志
- **受控命令集**：不提供任意远程命令执行入口，只暴露固定的运维子命令
- **上传安全**：上传文件先传临时路径，SHA-256 校验后原子替换
- **二维码管理**：`qr fetch` 一键拉取登录二维码，`qr refresh` 重启 NapCat 换新码

## 安装

Python 3.11+，唯一运行时依赖是 [Paramiko](https://www.paramiko.org/)：

```bash
uv run --with paramiko python lingna.py --help
# 或
pip install paramiko
python lingna.py --help
```

## 配置

复制 `.env.example`，至少设置：

```text
LINGNA_HOST=server.example
LINGNA_USER=ubuntu
LINGNA_KEY_FILE=C:\Users\you\.ssh\id_ed25519
LINGNA_KNOWN_HOSTS=C:\Users\you\.ssh\known_hosts
```

也可以设置 `LINGNA_PASSWORD`，但推荐 SSH 密钥登录。OneBot 配置操作另需 `LINGNA_ONEBOT_TOKEN`。

首次使用时先把服务器指纹写入 `known_hosts`，不要用 `--accept-host-key` 绕过校验。

## 常用命令

只读检查：

```bash
python lingna.py doctor            # 综合健康检查
python lingna.py --json status     # 服务状态（JSON 输出）
python lingna.py qr fetch          # 拉取登录二维码到当前目录
```

> 注意：`--json`、`--host` 等顶层参数必须写在子命令**前面**（argparse 规则）。

变更操作（无 `--apply` 时只显示 dry-run）：

```bash
python lingna.py restart napcat --apply
python lingna.py start all --apply
python lingna.py upload local.tar.gz /tmp/local.tar.gz --apply
python lingna.py configure onebot --apply
```

## 设计原则

- 默认只读，不执行宽泛 `pkill`，不自动切换 systemd 运行用户
- 不把任意 HTTP 4xx 当作服务健康
- 所有 secret 只从环境变量读取，日志不输出 secret
- 测试不连接真实服务器

## 本地验证

```bash
python -m compileall lingna_ops lingna.py tests
python -m unittest discover -s tests -v
python lingna.py --help
```

## License

[MITNC-1.0](LICENSE) — MIT + NO CLAUDE License

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)
