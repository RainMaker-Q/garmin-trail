# Garmin 数据同步工具

从 Garmin Connect 同步运动和健康数据到本地，支持中国区账号。

## 功能

- **活动数据同步**：跑步、骑行、游泳等运动记录，每次活动保存为单独文件
- **睡眠数据同步**：每日睡眠数据（精简版，仅保留关键指标）
- **中国区支持**：支持 garmin.cn 中国版账号
- **Token 持久化**：保存登录状态，避免频繁输入密码

## 安装

```bash
pip install -r requirements.txt
```

依赖：`garminconnect`, `pyyaml`

## 配置

1. 复制配置模板：
```bash
cp config/config.yaml.example config/config.yaml
```

2. 编辑 `config/config.yaml`：

```yaml
garmin:
  email: "你的邮箱"
  password: "你的密码"
  # 中国版账号设为 true
  china: true
  save_token: true
```

## 使用

```bash
# 同步所有数据（活动 + 睡眠）
python3 -m src.main --sync

# 仅同步活动数据
python3 -m src.main --sync --activities

# 仅同步睡眠数据
python3 -m src.main --sync --sleep

# 同步最近7天
python3 -m src.main --sync --days 7
```

## 数据存储

```
data/
├── activities/          # 活动数据
│   ├── 2026-03-08_running_571347953.json
│   └── 2026-03-03_treadmill_running_569818023.json
├── sleep/               # 睡眠数据（精简）
│   ├── sleep_2026-03-08.json
│   └── sleep_2026-03-07.json
└── tokens/              # 登录凭证
```

### 睡眠数据字段

```json
{
  "date": "2026-02-09",
  "sleep_start": "2026-02-09 07:39",
  "sleep_end": "2026-02-09 16:43",
  "total_sleep_hours": 8.53,
  "deep_sleep_hours": 1.72,
  "light_sleep_hours": 5.02,
  "rem_sleep_hours": 1.8,
  "sleep_score": 88,
  "sleep_quality": "GOOD",
  "avg_heart_rate": 53.0,
  "avg_spo2": 98.0
}
```

## 项目结构

```
garmin-trail/
├── config/              # 配置文件
│   ├── config.yaml      # 用户配置（gitignore）
│   └── config.yaml.example
├── src/                 # 源代码
│   ├── __init__.py
│   ├── main.py          # 主入口
│   └── garmin_client.py # Garmin API 封装
├── data/                # 同步的数据
│   ├── activities/      # 活动数据
│   ├── sleep/           # 睡眠数据
│   └── tokens/          # Token 缓存
├── requirements.txt     # Python 依赖
└── README.md
```

## 注意事项

- `config/config.yaml` 包含敏感信息，已加入 `.gitignore`
- Token 保存在 `data/tokens/`，有效期约 1 年
- 睡眠数据已精简，去除了每分钟原始数据，仅保留汇总指标