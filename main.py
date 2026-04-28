#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import signal
import argparse
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from file_organizer.classifier import FileClassifier, ClassificationLog
from file_organizer.monitor import FolderMonitor
from file_organizer.reporter import ReportGenerator


DEFAULT_WATCH_PATH = "./test_files"
DEFAULT_OUTPUT_PATH = "./organized"
DEFAULT_REPORT_FORMAT = "both"


class FileOrganizerApp:
    def __init__(
        self,
        watch_path: Optional[str] = None,
        output_path: Optional[str] = None,
        report_format: Optional[str] = None
    ):
        self.watch_path = os.path.abspath(watch_path or DEFAULT_WATCH_PATH)
        self.output_path = os.path.abspath(output_path or DEFAULT_OUTPUT_PATH)
        self.report_format = report_format or DEFAULT_REPORT_FORMAT
        
        self.classifier = FileClassifier(self.output_path)
        self.monitor: Optional[FolderMonitor] = None
        self.running = False
    
    def process_file(self, file_path: str) -> ClassificationLog:
        file_name = os.path.basename(file_path)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 处理: {file_name}...", end=" ", flush=True)
        
        log = self.classifier.classify_and_move(file_path)
        
        if log.success:
            print(f"✓ [{log.category}]")
            if log.magic_type:
                print(f"    识别: {log.magic_type[:50]}")
        else:
            print(f"✗ 失败: {log.error_message}")
        
        return log
    
    def organize_once(self):
        print("=" * 60)
        print("  📁 智能桌面文件管家 - 一次性分类模式")
        print("=" * 60)
        print(f"监控路径: {self.watch_path}")
        print(f"输出路径: {self.output_path}")
        print()
        
        os.makedirs(self.watch_path, exist_ok=True)
        os.makedirs(self.output_path, exist_ok=True)
        
        self.classifier.reset()
        
        files = []
        try:
            for entry in os.scandir(self.watch_path):
                if entry.is_file():
                    file_name = entry.name
                    if not file_name.startswith('.') and not file_name.startswith('~'):
                        files.append(entry.path)
        except Exception as e:
            print(f"❌ 扫描目录失败: {e}")
            return False
        
        if not files:
            print("ℹ️ 监控目录中没有需要处理的文件")
            return True
        
        print(f"� 发现 {len(files)} 个文件待处理...")
        print("-" * 60)
        
        for file_path in files:
            self.process_file(file_path)
        
        print("-" * 60)
        self._generate_report()
        
        return True
    
    def start_monitor(self):
        print("=" * 60)
        print("  � 智能桌面文件管家 - 实时监控模式")
        print("=" * 60)
        
        self.classifier.reset()
        
        def on_file_created(file_path: str):
            if not self.running:
                return
            self.process_file(file_path)
        
        self.monitor = FolderMonitor(
            watch_path=self.watch_path,
            output_path=self.output_path,
            callback=on_file_created
        )
        
        def signal_handler(sig, frame):
            print("\n\n⏹️ 收到停止信号，正在关闭监控...")
            self.running = False
            if self.monitor:
                self.monitor.stop()
            print("-" * 60)
            self._generate_report()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        self.monitor.start()
        self.running = True
        
        existing_files = self.monitor.scan_existing_files()
        if existing_files:
            print(f"📂 发现 {len(existing_files)} 个现有文件，开始处理...")
            for file_path in existing_files:
                self.process_file(file_path)
            print("-" * 60)
            print("✅ 现有文件处理完成，等待新文件...")
            print()
        
        while self.running:
            try:
                import time
                time.sleep(1)
            except KeyboardInterrupt:
                break
        
        return True
    
    def _generate_report(self):
        stats = self.classifier.get_stats()
        
        if stats.total_files == 0:
            print("ℹ️ 没有文件被处理，无需生成报表")
            return
        
        reporter = ReportGenerator()
        reporter.generate_report(
            stats=stats,
            watch_path=self.watch_path,
            output_path=self.output_path,
            format_type=self.report_format
        )


def main():
    parser = argparse.ArgumentParser(
        description="智能桌面文件管家 - 自动归类杂乱文件的命令行工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python main.py organize                    # 执行一次文件分类
  python main.py monitor                     # 启动监控模式
  python main.py -w ./downloads organize     # 指定监控路径
  python main.py -o ./sorted -w ./downloads monitor
        """
    )
    
    parser.add_argument(
        "-w", "--watch",
        type=str,
        default=None,
        help=f"监控文件夹路径 (默认: {DEFAULT_WATCH_PATH})"
    )
    
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help=f"输出文件夹路径 (默认: {DEFAULT_OUTPUT_PATH})"
    )
    
    parser.add_argument(
        "-f", "--format",
        type=str,
        choices=["terminal", "html", "both"],
        default="both",
        help="报表输出格式 (默认: both)"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    subparsers.add_parser(
        "organize",
        help="执行一次文件分类操作"
    )
    
    subparsers.add_parser(
        "monitor",
        help="启动实时监控模式，持续监控文件夹变化"
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    app = FileOrganizerApp(
        watch_path=args.watch,
        output_path=args.output,
        report_format=args.format
    )
    
    if args.command == "organize":
        success = app.organize_once()
        sys.exit(0 if success else 1)
    elif args.command == "monitor":
        success = app.start_monitor()
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
