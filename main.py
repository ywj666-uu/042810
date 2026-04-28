#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os
import signal
import argparse
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from file_organizer.config import ConfigLoader, OrganizerConfig
from file_organizer.classifier import FileClassifier
from file_organizer.monitor import FolderMonitor
from file_organizer.reporter import ReportGenerator


class FileOrganizerApp:
    def __init__(self, config_path: Optional[str] = None):
        self.config_loader = ConfigLoader(config_path)
        self.config: Optional[OrganizerConfig] = None
        self.classifier: Optional[FileClassifier] = None
        self.monitor: Optional[FolderMonitor] = None
        self.running = False
    
    def load_config(self) -> bool:
        try:
            self.config = self.config_loader.load()
            self.classifier = FileClassifier(self.config)
            return True
        except Exception as e:
            print(f"❌ 加载配置文件失败: {e}")
            return False
    
    def organize_once(self):
        if not self.config or not self.classifier:
            print("❌ 配置未加载")
            return False
        
        watch_path = os.path.abspath(self.config.watch_path)
        
        if not os.path.exists(watch_path):
            print(f"⚠️ 监控路径不存在，创建目录: {watch_path}")
            os.makedirs(watch_path, exist_ok=True)
            print("ℹ️ 监控目录已创建，当前为空，无需处理")
            return True
        
        files = []
        try:
            for entry in os.scandir(watch_path):
                if entry.is_file():
                    files.append(entry.path)
        except Exception as e:
            print(f"❌ 扫描目录失败: {e}")
            return False
        
        if not files:
            print("ℹ️ 监控目录中没有需要处理的文件")
            return True
        
        print(f"📁 发现 {len(files)} 个文件待处理...")
        print("-" * 60)
        
        self.classifier.reset()
        
        for file_path in files:
            file_name = os.path.basename(file_path)
            print(f"处理中: {file_name}...", end=" ", flush=True)
            
            result = self.classifier.classify_and_move(file_path)
            
            if result.success:
                print(f"✓ 归类到 [{result.category_name}]")
            else:
                print(f"✗ 失败: {result.error_message}")
        
        print("-" * 60)
        self._generate_report()
        
        return True
    
    def start_monitor(self):
        if not self.config or not self.classifier:
            print("❌ 配置未加载")
            return False
        
        watch_path = os.path.abspath(self.config.watch_path)
        output_path = os.path.abspath(self.config.output_path)
        
        print(f"🔍 启动文件夹监控模式...")
        print(f"   监控路径: {watch_path}")
        print(f"   输出路径: {output_path}")
        print(f"   按 Ctrl+C 停止监控")
        print("-" * 60)
        
        if not os.path.exists(watch_path):
            os.makedirs(watch_path, exist_ok=True)
        
        self.classifier.reset()
        self.running = True
        
        def on_file_created(file_path: str):
            if not self.running:
                return
            
            file_name = os.path.basename(file_path)
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"\n[{timestamp}] 检测到新文件: {file_name}")
            print(f"   处理中...", end=" ", flush=True)
            
            result = self.classifier.classify_and_move(file_path)
            
            if result.success:
                print(f"✓ 归类到 [{result.category_name}]")
            else:
                print(f"✗ 失败: {result.error_message}")
        
        self.monitor = FolderMonitor(watch_path, on_file_created)
        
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
        
        while self.running:
            try:
                import time
                time.sleep(1)
            except KeyboardInterrupt:
                break
        
        return True
    
    def _generate_report(self):
        if not self.config or not self.classifier:
            return
        
        reporter = ReportGenerator()
        
        stats = self.classifier.get_stats()
        results = self.classifier.get_results()
        
        if stats.total_files == 0:
            print("ℹ️ 没有文件被处理，无需生成报表")
            return
        
        reporter.generate_report(
            stats=stats,
            results=results,
            watch_path=self.config.watch_path,
            output_path=self.config.output_path,
            format_type=self.config.report_format
        )


def main():
    parser = argparse.ArgumentParser(
        description="智能桌面文件管家 - 自动归类杂乱文件的命令行工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python main.py organize          # 执行一次文件分类
  python main.py monitor           # 启动监控模式
  python main.py -c my_config.yaml organize  # 使用自定义配置文件
        """
    )
    
    parser.add_argument(
        "-c", "--config",
        type=str,
        default=None,
        help="指定配置文件路径 (默认: config.yaml)"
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
    
    print("=" * 60)
    print("  📁 智能桌面文件管家 v1.0")
    print("=" * 60)
    
    app = FileOrganizerApp(args.config)
    
    if not app.load_config():
        sys.exit(1)
    
    print(f"✅ 配置文件加载成功")
    
    if args.command == "organize":
        success = app.organize_once()
        sys.exit(0 if success else 1)
    elif args.command == "monitor":
        success = app.start_monitor()
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
