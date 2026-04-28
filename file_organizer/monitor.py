import os
import time
import threading
from datetime import datetime
from typing import Callable, Dict, Any, Optional, List, Set
from pathlib import Path
from queue import Queue


try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileModifiedEvent
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False


FileHandlerCallback = Callable[[str], Any]


class WatchdogFileHandler(FileSystemEventHandler):
    def __init__(
        self,
        watch_path: str,
        callback: FileHandlerCallback,
        settle_time: float = 1.0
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
                    target=self._check_pending_files,
                    daemon=True
                )
                self._checker_thread.start()
    
    def _check_pending_files(self):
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


class FolderMonitor:
    def __init__(
        self,
        watch_path: str,
        output_path: str,
        callback: FileHandlerCallback
    ):
        if not WATCHDOG_AVAILABLE:
            raise ImportError(
                "watchdog 库未安装，请运行: pip install watchdog"
            )
        
        self.watch_path = os.path.abspath(watch_path)
        self.output_path = os.path.abspath(output_path)
        self.callback = callback
        
        self._observer: Optional[Observer] = None
        self._event_handler: Optional[WatchdogFileHandler] = None
        self._running = False
    
    def start(self):
        if self._running:
            return
        
        os.makedirs(self.watch_path, exist_ok=True)
        os.makedirs(self.output_path, exist_ok=True)
        
        self._event_handler = WatchdogFileHandler(
            watch_path=self.watch_path,
            callback=self.callback,
            settle_time=1.0
        )
        
        self._observer = Observer()
        self._observer.schedule(
            self._event_handler,
            self.watch_path,
            recursive=False
        )
        
        self._observer.start()
        self._running = True
        
        print(f"📂 文件夹监控已启动")
        print(f"   监控路径: {self.watch_path}")
        print(f"   输出路径: {self.output_path}")
        print(f"   按 Ctrl+C 停止监控\n")
    
    def stop(self):
        if not self._running:
            return
        
        if self._event_handler:
            self._event_handler.stop()
        
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5.0)
        
        self._running = False
        print("\n⏹️ 文件夹监控已停止")
    
    def is_running(self) -> bool:
        return self._running
    
    def scan_existing_files(self) -> List[str]:
        files = []
        if os.path.exists(self.watch_path):
            for entry in os.scandir(self.watch_path):
                if entry.is_file():
                    file_name = entry.name
                    if not file_name.startswith('.') and not file_name.startswith('~'):
                        files.append(entry.path)
        return files
