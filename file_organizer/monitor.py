import os
import shutil
import time
import threading
import signal
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from pathlib import Path
from collections import defaultdict


try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileModifiedEvent
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False


from .classification_rules import (
    ClassificationEngine,
    ClassificationResult,
    FileMetadata,
    Category
)


@dataclass
class LogEntry:
    timestamp: datetime
    file_path: str
    file_name: str
    category: str
    matched_rule: str
    confidence: int
    destination_path: str
    success: bool
    error_message: str = ""
    mime_type: Optional[str] = None
    magic_description: Optional[str] = None
    file_size: int = 0


@dataclass
class SessionStats:
    session_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    total_files: int = 0
    successful: int = 0
    failed: int = 0
    category_counts: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    logs: List[LogEntry] = field(default_factory=list)


class FileMover:
    def __init__(self, output_base_path: str):
        self.output_base_path = os.path.abspath(output_base_path)
        self._category_dirs: Dict[str, str] = {}
    
    def get_destination_dir(self, category: Category) -> str:
        category_name = category.value
        if category_name not in self._category_dirs:
            dir_path = os.path.join(self.output_base_path, category_name)
            os.makedirs(dir_path, exist_ok=True)
            self._category_dirs[category_name] = dir_path
        return self._category_dirs[category_name]
    
    def get_unique_path(self, dest_dir: str, file_name: str) -> str:
        base_name, extension = os.path.splitext(file_name)
        dest_path = os.path.join(dest_dir, file_name)
        
        counter = 1
        while os.path.exists(dest_path):
            new_name = f"{base_name}_{counter}{extension}"
            dest_path = os.path.join(dest_dir, new_name)
            counter += 1
        
        return dest_path
    
    def move_file(self, source_path: str, category: Category) -> str:
        source_path = os.path.abspath(source_path)
        
        if not os.path.exists(source_path):
            raise FileNotFoundError(f"源文件不存在: {source_path}")
        
        dest_dir = self.get_destination_dir(category)
        file_name = os.path.basename(source_path)
        dest_path = self.get_unique_path(dest_dir, file_name)
        
        shutil.move(source_path, dest_path)
        
        return dest_path


class Logger:
    def __init__(self):
        self._logs: List[LogEntry] = []
        self._lock = threading.Lock()
    
    def log_success(
        self,
        file_path: str,
        category: Category,
        matched_rule: str,
        confidence: int,
        destination_path: str,
        metadata: Optional[FileMetadata] = None
    ) -> LogEntry:
        entry = LogEntry(
            timestamp=datetime.now(),
            file_path=file_path,
            file_name=os.path.basename(file_path),
            category=category.value,
            matched_rule=matched_rule,
            confidence=confidence,
            destination_path=destination_path,
            success=True,
            mime_type=metadata.mime_type if metadata else None,
            magic_description=metadata.magic_description if metadata else None,
            file_size=metadata.file_size if metadata else 0
        )
        
        with self._lock:
            self._logs.append(entry)
        
        return entry
    
    def log_failure(
        self,
        file_path: str,
        error_message: str,
        metadata: Optional[FileMetadata] = None
    ) -> LogEntry:
        entry = LogEntry(
            timestamp=datetime.now(),
            file_path=file_path,
            file_name=os.path.basename(file_path),
            category="错误",
            matched_rule="",
            confidence=0,
            destination_path="",
            success=False,
            error_message=error_message,
            mime_type=metadata.mime_type if metadata else None,
            magic_description=metadata.magic_description if metadata else None,
            file_size=metadata.file_size if metadata else 0
        )
        
        with self._lock:
            self._logs.append(entry)
        
        return entry
    
    def get_all_logs(self) -> List[LogEntry]:
        with self._lock:
            return list(self._logs)
    
    def get_stats(self) -> SessionStats:
        stats = SessionStats(
            session_id=datetime.now().strftime("%Y%m%d_%H%M%S"),
            start_time=datetime.now()
        )
        
        with self._lock:
            stats.total_files = len(self._logs)
            stats.successful = sum(1 for log in self._logs if log.success)
            stats.failed = sum(1 for log in self._logs if not log.success)
            
            for log in self._logs:
                stats.category_counts[log.category] += 1
            
            stats.logs = list(self._logs)
        
        stats.end_time = datetime.now()
        return stats
    
    def clear(self):
        with self._lock:
            self._logs.clear()


class SmartFolderMonitor:
    def __init__(
        self,
        watch_path: str,
        output_path: str,
        report_callback: Optional[Callable[[SessionStats], None]] = None
    ):
        if not WATCHDOG_AVAILABLE:
            raise ImportError(
                "watchdog 库未安装，请运行: pip install watchdog"
            )
        
        self.watch_path = os.path.abspath(watch_path)
        self.output_path = os.path.abspath(output_path)
        self.report_callback = report_callback
        
        self._engine = ClassificationEngine()
        self._mover = FileMover(output_path)
        self._logger = Logger()
        
        self._observer: Optional[Observer] = None
        self._event_handler: Optional['_MonitorHandler'] = None
        self._running = False
        self._session_start_time: Optional[datetime] = None
        
        os.makedirs(self.watch_path, exist_ok=True)
        os.makedirs(self.output_path, exist_ok=True)
    
    def process_file(self, file_path: str) -> LogEntry:
        file_path = os.path.abspath(file_path)
        file_name = os.path.basename(file_path)
        
        if not os.path.exists(file_path) or not os.path.isfile(file_path):
            return self._logger.log_failure(file_path, "文件不存在或不是文件")
        
        if file_name.startswith('.') or file_name.startswith('~'):
            return self._logger.log_failure(file_path, "跳过临时文件")
        
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 处理: {file_name}", end=" ", flush=True)
        
        try:
            category, matched_rule, confidence, metadata = self._engine.classify(file_path)
            
            dest_path = self._mover.move_file(file_path, category)
            
            entry = self._logger.log_success(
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
            
            return entry
            
        except Exception as e:
            entry = self._logger.log_failure(file_path, str(e))
            print(f"✗ 失败: {e}")
            return entry
    
    def process_existing_files(self) -> int:
        files = []
        try:
            for entry in os.scandir(self.watch_path):
                if entry.is_file():
                    file_name = entry.name
                    if not file_name.startswith('.') and not file_name.startswith('~'):
                        files.append(entry.path)
        except Exception as e:
            print(f"扫描现有文件时出错: {e}")
            return 0
        
        if not files:
            return 0
        
        print(f"📂 发现 {len(files)} 个现有文件，开始处理...")
        print("-" * 60)
        
        for file_path in files:
            self.process_file(file_path)
        
        return len(files)
    
    def start(self, process_existing: bool = True):
        if self._running:
            return
        
        self._session_start_time = datetime.now()
        self._logger.clear()
        
        self._event_handler = _MonitorHandler(
            watch_path=self.watch_path,
            callback=self.process_file
        )
        
        self._observer = Observer()
        self._observer.schedule(
            self._event_handler,
            self.watch_path,
            recursive=False
        )
        
        self._observer.start()
        self._running = True
        
        print("=" * 60)
        print("  📁 智能桌面文件管家 - 实时监控模式")
        print("=" * 60)
        print(f"监控路径: {self.watch_path}")
        print(f"输出路径: {self.output_path}")
        print(f"启动时间: {self._session_start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)
        print()
        
        if process_existing:
            count = self.process_existing_files()
            if count > 0:
                print("-" * 60)
                print("✅ 现有文件处理完成，等待新文件...")
            else:
                print("ℹ️ 监控目录为空，等待新文件...")
            print()
        
        try:
            while self._running:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n\n⏹️ 收到停止信号...")
            self.stop()
    
    def stop(self):
        if not self._running:
            return
        
        self._running = False
        
        if self._event_handler:
            self._event_handler.stop()
        
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5.0)
        
        stats = self._logger.get_stats()
        
        print("\n" + "=" * 60)
        print("  📊 监控会话结束")
        print("=" * 60)
        print(f"总文件数: {stats.total_files}")
        print(f"成功: {stats.successful}")
        print(f"失败: {stats.failed}")
        print("=" * 60)
        
        if self.report_callback:
            self.report_callback(stats)


class _MonitorHandler(FileSystemEventHandler):
    def __init__(
        self,
        watch_path: str,
        callback: Callable[[str], Any],
        settle_time: float = 1.5
    ):
        self.watch_path = os.path.abspath(watch_path)
        self.callback = callback
        self.settle_time = settle_time
        
        self._pending_files: Dict[str, float] = {}
        self._lock = threading.Lock()
        self._checker_thread: Optional[threading.Thread] = None
        self._running = True
    
    def stop(self):
        self._running = False
    
    def on_created(self, event):
        if isinstance(event, FileCreatedEvent):
            self._handle_file(event.src_path)
    
    def on_modified(self, event):
        if isinstance(event, FileModifiedEvent):
            self._handle_file(event.src_path)
    
    def _handle_file(self, file_path: str):
        if not self._running:
            return
        
        file_path = os.path.abspath(file_path)
        
        if os.path.dirname(file_path) != self.watch_path:
            return
        
        if not os.path.isfile(file_path):
            return
        
        file_name = os.path.basename(file_path)
        if file_name.startswith('.') or file_name.startswith('~'):
            return
        
        with self._lock:
            self._pending_files[file_path] = time.time()
            
            if self._checker_thread is None or not self._checker_thread.is_alive():
                self._checker_thread = threading.Thread(
                    target=self._check_pending,
                    daemon=True
                )
                self._checker_thread.start()
    
    def _check_pending(self):
        while self._running:
            ready_files: List[str] = []
            
            with self._lock:
                current_time = time.time()
                
                for file_path, last_modified in list(self._pending_files.items()):
                    if current_time - last_modified >= self.settle_time:
                        if os.path.exists(file_path) and os.path.isfile(file_path):
                            try:
                                with open(file_path, 'rb'):
                                    pass
                                ready_files.append(file_path)
                            except Exception:
                                pass
                        
                        del self._pending_files[file_path]
                
                if not self._pending_files:
                    break
            
            for file_path in ready_files:
                try:
                    self.callback(file_path)
                except Exception as e:
                    print(f"处理文件时出错: {file_path}, 错误: {e}")
            
            time.sleep(0.2)
