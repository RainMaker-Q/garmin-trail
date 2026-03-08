"""Garmin Connect API 封装模块"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import yaml

try:
    from garminconnect import Garmin
    import garth
except ImportError:
    Garmin = None
    garth = None


class GarminClient:
    """Garmin Connect 客户端封装"""

    def __init__(self, config_path: str = "config/config.yaml"):
        self.config = self._load_config(config_path)
        self.client: Optional[Garmin] = None
        self.token_dir = Path(self.config.get("garmin", {}).get("token_dir", "data/tokens"))
        self.data_dir = Path("data")

    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        path = Path(config_path)
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        return {}

    def login(self) -> bool:
        """登录 Garmin Connect"""
        if Garmin is None:
            raise ImportError("请安装 garminconnect: pip install garminconnect")

        garmin_config = self.config.get("garmin", {})
        email = garmin_config.get("email", "")
        password = garmin_config.get("password", "")
        is_china = garmin_config.get("china", False)

        if not email or not password or email == "your-email@example.com":
            raise ValueError("请在 config/config.yaml 中配置 Garmin 账号信息")

        # 尝试使用已保存的 token 登录
        if garmin_config.get("save_token", True):
            self.token_dir.mkdir(parents=True, exist_ok=True)
            try:
                # 配置 domain 后再恢复 token
                domain = "garmin.cn" if is_china else "garmin.com"
                garth.configure(domain=domain)
                garth.resume(str(self.token_dir))
                self.client = Garmin(email, password, is_cn=is_china)
                self.client.login()
                print("✓ 使用已保存的 token 登录成功")
                return True
            except Exception as e:
                print(f"Token 无效: {e}")
                print("使用账号密码登录...")

        # 使用账号密码登录
        try:
            # 配置 garth 使用中国区并登录
            domain = "garmin.cn" if is_china else "garmin.com"
            garth.configure(domain=domain)
            garth.login(email, password)

            # 保存 token
            if garmin_config.get("save_token", True):
                self.token_dir.mkdir(parents=True, exist_ok=True)
                garth.save(str(self.token_dir))
                print("✓ Token 已保存")

            # 创建 Garmin 客户端（使用 garth 已登录的 session）
            self.client = Garmin(email, password, is_cn=is_china)
            self.client.login()

            print("✓ 登录成功")
            return True
        except Exception as e:
            print(f"✗ 登录失败: {e}")
            return False

    def sync_activities(self, days: int = 30) -> list:
        """同步活动数据，每次活动保存为单独文件（增量更新）

        Args:
            days: 同步最近多少天的数据

        Returns:
            新增活动列表
        """
        if not self.client:
            raise RuntimeError("请先调用 login() 登录")

        cache_path = self.data_dir / "activities"
        cache_path.mkdir(parents=True, exist_ok=True)

        # 获取所有活动
        activities = self.client.get_activities(0, days * 3)

        # 过滤最近 days 天的活动
        cutoff_date = datetime.now() - timedelta(days=days)
        recent_activities = []

        for activity in activities:
            start_time_str = activity.get("startTimeLocal", "")
            if start_time_str:
                try:
                    start_time = datetime.strptime(start_time_str, "%Y-%m-%d %H:%M:%S")
                    if start_time >= cutoff_date:
                        recent_activities.append(activity)
                except ValueError:
                    recent_activities.append(activity)

        # 增量保存：只保存不存在的文件
        new_activities = []
        skipped = 0

        for activity in recent_activities:
            activity_id = activity.get("activityId")
            start_time_str = activity.get("startTimeLocal", "")
            activity_type = activity.get("activityType", {}).get("typeKey", "unknown")

            # 文件名: 日期_类型_ID.json
            date_str = start_time_str[:10] if start_time_str else "unknown"
            filename = f"{date_str}_{activity_type}_{activity_id}.json"
            filepath = cache_path / filename

            if filepath.exists():
                skipped += 1
                continue

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(activity, f, ensure_ascii=False, indent=2)
            new_activities.append(activity)

        print(f"✓ 活动同步完成: {len(new_activities)} 条新增, {skipped} 条已存在")
        return new_activities

    def sync_sleep(self, days: int = 30) -> list:
        """同步睡眠数据，每天保存为单独文件（增量更新，仅保留关键信息）

        Args:
            days: 同步最近多少天的数据

        Returns:
            新增睡眠数据列表
        """
        if not self.client:
            raise RuntimeError("请先调用 login() 登录")

        cache_path = self.data_dir / "sleep"
        cache_path.mkdir(parents=True, exist_ok=True)

        new_sleep_data = []
        skipped = 0
        no_data = 0

        # 按天获取睡眠数据
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")

            # 检查文件是否已存在
            filename = f"sleep_{date}.json"
            filepath = cache_path / filename

            if filepath.exists():
                skipped += 1
                continue

            try:
                sleep_data = self.client.get_sleep_data(date)

                if sleep_data and sleep_data.get("dailySleepDTO"):
                    # 提取关键睡眠信息
                    summary = self._extract_sleep_summary(sleep_data, date)
                    new_sleep_data.append(summary)

                    with open(filepath, "w", encoding="utf-8") as f:
                        json.dump(summary, f, ensure_ascii=False, indent=2)
                else:
                    no_data += 1
            except Exception as e:
                # 某天没有数据是正常的，跳过
                no_data += 1

        print(f"✓ 睡眠同步完成: {len(new_sleep_data)} 天新增, {skipped} 天已存在, {no_data} 天无数据")
        return new_sleep_data

    def _extract_sleep_summary(self, sleep_data: dict, date: str) -> dict:
        """提取睡眠关键信息"""
        dto = sleep_data.get("dailySleepDTO", {})
        sleep_scores = dto.get("sleepScores", {})

        # 睡眠阶段时长（转换为小时）
        deep_sleep = dto.get("deepSleepSeconds", 0)
        light_sleep = dto.get("lightSleepSeconds", 0)
        rem_sleep = dto.get("remSleepSeconds", 0)
        awake_sleep = dto.get("awakeSleepSeconds", 0)
        total_sleep = dto.get("sleepTimeSeconds", 0)

        summary = {
            "date": date,
            "sleep_start": self._format_timestamp(dto.get("sleepStartTimestampLocal")),
            "sleep_end": self._format_timestamp(dto.get("sleepEndTimestampLocal")),
            "total_sleep_hours": round(total_sleep / 3600, 2),
            "deep_sleep_hours": round(deep_sleep / 3600, 2),
            "light_sleep_hours": round(light_sleep / 3600, 2),
            "rem_sleep_hours": round(rem_sleep / 3600, 2),
            "awake_hours": round(awake_sleep / 3600, 2),
            "deep_sleep_percent": round(deep_sleep / total_sleep * 100, 1) if total_sleep else 0,
            "light_sleep_percent": round(light_sleep / total_sleep * 100, 1) if total_sleep else 0,
            "rem_sleep_percent": round(rem_sleep / total_sleep * 100, 1) if total_sleep else 0,
            "awake_count": dto.get("awakeCount", 0),
            "sleep_score": sleep_scores.get("overall", {}).get("value"),
            "sleep_quality": sleep_scores.get("overall", {}).get("qualifierKey"),
            "avg_heart_rate": dto.get("avgHeartRate"),
            "avg_spo2": dto.get("averageSpO2Value"),
            "avg_stress": dto.get("avgSleepStress"),
            "avg_respiration": dto.get("averageRespirationValue"),
        }

        # 小睡信息
        nap_seconds = dto.get("napTimeSeconds", 0)
        if nap_seconds:
            summary["nap_hours"] = round(nap_seconds / 3600, 2)

        return summary

    def _format_timestamp(self, timestamp_ms: Optional[int]) -> Optional[str]:
        """将毫秒时间戳转换为可读格式"""
        if not timestamp_ms:
            return None
        return datetime.fromtimestamp(timestamp_ms / 1000).strftime("%Y-%m-%d %H:%M")

    def get_activities(self, limit: int = 50, activity_type: str = None) -> list:
        """获取活动列表

        Args:
            limit: 获取数量限制
            activity_type: 活动类型过滤

        Returns:
            活动列表
        """
        if not self.client:
            raise RuntimeError("请先调用 login() 登录")

        activities = self.client.get_activities(0, limit)

        if activity_type:
            if activity_type == "all_running":
                running_types = {"running", "treadmill_running", "trail_running", "track_running"}
                activities = [a for a in activities if a.get("activityType", {}).get("typeKey") in running_types]
            else:
                activities = [a for a in activities if a.get("activityType", {}).get("typeKey") == activity_type]

        return activities

    def get_sleep(self, date: str) -> dict:
        """获取指定日期的睡眠数据

        Args:
            date: 日期字符串 (YYYY-MM-DD)

        Returns:
            睡眠数据
        """
        if not self.client:
            raise RuntimeError("请先调用 login() 登录")

        return self.client.get_sleep_data(date)

    def get_daily_stats(self, date: str) -> dict:
        """获取每日统计

        Args:
            date: 日期字符串 (YYYY-MM-DD)

        Returns:
            每日统计数据
        """
        if not self.client:
            raise RuntimeError("请先调用 login() 登录")

        return self.client.get_stats(date)