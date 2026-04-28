#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import signal
import argparse
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


DEFAULT_WATCH_PATH = "./test_files"
DEFAULT_OUTPUT_PATH = "./organized"


def run_monitor_mode(
    watch_path: str,
    output_path: str,
    process_existing: bool = True,
    generate_chart: bool = True
):
    from file_organizer.monitor import SmartFolderMonitor, SessionStats
    from file_organizer.report_generator import ReportGenerator
    
    report_gen = ReportGenerator()
    
    def on_session_end(stats: SessionStats):
        if stats.total_files > 0:
            print("\n" + "=" * 60)
            print("  📊 生成报表...")
            print("=" * 60)
            report_gen.generate(
                stats=stats,
                output_path=output_path,
                format_type="both",
                generate_chart=generate_chart
            )
    
    monitor = SmartFolderMonitor(
        watch_path=watch_path,
        output_path=output_path,
        report_callback=on_session_end
    )
    
    monitor.start(process_existing=process_existing)


def run_organize_mode(
    watch_path: str,
    output_path: str,
    generate_chart: bool = True
):
    from file_organizer.classification_rules import ClassificationEngine, Category
    from file_organizer.monitor import FileMover, Logger, SessionStats
    from file_organizer.report_generator import ReportGenerator
    
    print("=" * 60)
    print("  📁 智能桌面文件管家 - 一次性分类模式")
    print("=" * 60)
    print(f"监控路径: {watch_path}")
    print(f"输出路径: {output_path}")
    print(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print()
    
    os.makedirs(watch_path, exist_ok=True)
    os.makedirs(output_path, exist_ok=True)
    
    engine = ClassificationEngine()
    mover = FileMover(output_path)
    logger = Logger()
    
    files = []
    try:
        for entry in os.scandir(watch_path):
            if entry.is_file():
                file_name = entry.name
                if not file_name.startswith('.') and not file_name.startswith('~'):
                    files.append(entry.path)
    except Exception as e:
        print(f"❌ 扫描目录失败: {e}")
        sys.exit(1)
    
    if not files:
        print("ℹ️ 监控目录中没有需要处理的文件")
        sys.exit(0)
    
    print(f"📂 发现 {len(files)} 个文件待处理...")
    print("-" * 60)
    
    for file_path in files:
        file_name = os.path.basename(file_path)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 处理: {file_name}", end=" ", flush=True)
        
        try:
            category, matched_rule, confidence, metadata = engine.classify(file_path)
            
            dest_path = mover.move_file(file_path, category)
            
            logger.log_success(
                file_path=file_path,
                category=category,
                matched_rule=matched_rule,
                confidence=confidence,
                destination_path=dest_path,
                metadata=metadata
            )
            
            print(f"✓ [{category.value}] (规则: {matched_rule})")
            if metadata and metadata.magic_description:
                print(f"    识别: {metadata.magic_description[:50]}")
                
        except Exception as e:
            logger.log_failure(file_path, str(e))
            print(f"✗ 失败: {e}")
    
    print("-" * 60)
    
    stats = logger.get_stats()
    
    if stats.total_files > 0:
        print("\n" + "=" * 60)
        print("  📊 生成报表...")
        print("=" * 60)
        
        report_gen = ReportGenerator()
        report_gen.generate(
            stats=stats,
            output_path=output_path,
            format_type="both",
            generate_chart=generate_chart
        )


def main():
    parser = argparse.ArgumentParser(
        description="智能桌面文件管家 - 自动归类杂乱文件的命令行工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
核心流程:
  1. 监控 (watchdog) → 2. 识别 (python-magic/Pillow) → 3. 分类 (规则引擎) 
  → 4. 移动 (shutil) → 5. 记录 (Logger) → 6. 报表 (matplotlib/HTML)

示例用法:
  python main.py organize                    # 执行一次文件分类
  python main.py monitor                     # 启动实时监控模式
  python main.py -w ./downloads organize     # 指定监控路径
  python main.py -w ./downloads -o ./sorted monitor
        """
    )
    
    parser.add_argument(
        "-w", "--watch",
        type=str,
        default=DEFAULT_WATCH_PATH,
        help=f"监控文件夹路径 (默认: {DEFAULT_WATCH_PATH})"
    )
    
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=DEFAULT_OUTPUT_PATH,
        help=f"输出文件夹路径 (默认: {DEFAULT_OUTPUT_PATH})"
    )
    
    parser.add_argument(
        "--no-chart",
        action="store_true",
        help="不生成 matplotlib 图表"
    )
    
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="监控模式下跳过现有文件"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    subparsers.add_parser(
        "organize",
        help="执行一次文件分类操作（完整链路：识别→分类→移动→报表）"
    )
    
    subparsers.add_parser(
        "monitor",
        help="启动实时监控模式（持续监听文件夹变化）"
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    watch_path = os.path.abspath(args.watch)
    output_path = os.path.abspath(args.output)
    generate_chart = not args.no_chart
    
    if args.command == "organize":
        run_organize_mode(
            watch_path=watch_path,
            output_path=output_path,
            generate_chart=generate_chart
        )
    elif args.command == "monitor":
        run_monitor_mode(
            watch_path=watch_path,
            output_path=output_path,
            process_existing=not args.skip_existing,
            generate_chart=generate_chart
        )


if __name__ == "__main__":
    main()
