"""Garmin Connect 数据同步工具"""

import argparse
import sys
from pathlib import Path

from .garmin_client import GarminClient


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Garmin Connect 数据同步工具")
    parser.add_argument(
        "--sync",
        "-s",
        action="store_true",
        help="从 Garmin Connect 同步数据",
    )
    parser.add_argument(
        "--days",
        "-d",
        type=int,
        default=30,
        help="同步最近多少天的数据 (默认: 30)",
    )
    parser.add_argument(
        "--config",
        "-c",
        type=str,
        default="config/config.yaml",
        help="配置文件路径",
    )
    parser.add_argument(
        "--activities",
        action="store_true",
        help="同步活动数据",
    )
    parser.add_argument(
        "--sleep",
        action="store_true",
        help="同步睡眠数据",
    )

    args = parser.parse_args()

    # 如果没有指定任何同步类型，默认同步所有
    sync_all = not (args.activities or args.sleep)

    # 初始化客户端
    client = GarminClient(config_path=args.config)

    if args.sync:
        # 登录
        print("正在连接 Garmin Connect...")
        if not client.login():
            print("登录失败，请检查配置")
            sys.exit(1)

        print(f"正在同步最近 {args.days} 天的数据...")

        # 同步活动数据
        if sync_all or args.activities:
            activities = client.sync_activities(days=args.days)
            if activities:
                print(f"  活动数据: {len(activities)} 条")

        # 同步睡眠数据
        if sync_all or args.sleep:
            sleep_data = client.sync_sleep(days=args.days)
            if sleep_data:
                print(f"  睡眠数据: {len(sleep_data)} 天")

        print("同步完成!")
    else:
        print("请使用 --sync 参数同步数据")
        print("  --activities  仅同步活动数据")
        print("  --sleep       仅同步睡眠数据")
        print("  不指定则同步全部数据")


if __name__ == "__main__":
    main()