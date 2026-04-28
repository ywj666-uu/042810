import os
import time
import threading
from datetime import datetime
from typing import Callable, Dict, Any, Optional, List, Set
from pathlib import Path


try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileModifiedEvent
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False


FileCallback = Callable[[str], None]


class PollingMonitor:
    def __init__(self, watch_path: str, callback: FileCallback, poll_interval: float = 2.0):
        self.watch_path = os.path.abspath(watch_path)
        self.callback = callback
        self.poll_interval = poll_interval
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._known_files: Set[str] = set()
        self._lock = threading.Lock()
    
    def _scan_files(self) -> Set[str]:
        files = set()
        if os.path.exists(self.watch_path):
            for entry in os.scandir(self.watch_path):
                if entry.is_file():
                    files.add(entry.path)
        return files
    
    def _poll_loop(self):
        with self._lock:
            self._known_files = self._scan_files()
        
        while self._running:
            time.sleep(self.poll_interval)
            
            with self._lock:
                current_files = self._scan_files()
                new_files = current_files - self._known_files
                
                for file_path in new_files:
                    try:
                        if os.path.exists(file_path) and os.path.isfile(file_path):
                            self.callback(file_path)
                    except Exception:
                        pass
                
                self._known_files = current_files
    
    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()
    
    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=5.0)
    
    def is_running(self) -> bool:
        return self._running


if WATCHDOG_AVAILABLE:
    class WatchdogHandler(FileSystemEventHandler):
        def __init__(self, callback: FileCallback, watch_path: str):
            self.callback = callback
            self.watch_path = os.path.abspath(watch_path)
            self._pending_files: Dict[str, float] = {}
            self._lock = threading.Lock()
            self._settle_time = 1.0
        
        def on_created(self, event):
            if isinstance(event, FileCreatedEvent):
                self._handle_file(event.src_path)
        
        def on_modified(self, event):
            if isinstance(event, FileModifiedEvent):
                self._handle_file(event.src_path)
        
        def _handle_file(self, file_path: str):
            file_path = os.path.abspath(file_path)
            
            if not os.path.dirname(file_path) == self.watch_path:
                return
            
            if not os.path.isfile(file_path):
                return
            
            with self._lock:
                self._pending_files[file_path] = time.time()
                
                if not hasattr(self, '_checker_thread') or not self._checker_thread.is_alive():
                    self._checker_thread = threading.Thread(target=self._check_pending, daemon=True)
                    self._checker_thread.start()
        
        def _check_pending(self):
            while True:
                with self._lock:
                    current_time = time.time()
                    ready_files = [
                        f for f, t in self._pending_files.items()
                        if current_time - t >= self._settle_time
                    ]
                    
                    for f in ready_files:
                        del self._pending_files[f]
                    
                    if not self._pending_files:
                        break
                
                for file_path in ready_files:
                    try:
                        if os.path.exists(file_path) and os.path.isfile(file_path):
                            self.callback(file_path)
                    except Exception:
                        pass
                
                time.sleep(0.5)


class FolderMonitor:
    def __init__(self, watch_path: str, callback: FileCallback, use_watchdog: bool = True):
        self.watch_path = os.path.abspath(watch_path)
        self.callback = callback
        self._monitor = None
        self._use_watchdog = use_watchdog and WATCHDOG_AVAILABLE
    
    def start(self):
        if self._monitor and self._monitor.is_running():
            return
        
        if not os.path.exists(self.watch_path):
            os.makedirs(self.watch_path, exist_ok=True)
        
        if self._use_watchdog and WATCHDOG_AVAILABLE:
            observer = Observer()
            handler = WatchdogHandler(self.callback, self.watch_path)
            observer.schedule(handler, self.watch_path, recursive=False)
            observer.start()
            self._monitor = observer
        else:
            self._monitor = PollingMonitor(self.watch_path, self.callback)
            self._monitor.start()
    
    def stop(self):
        if self._monitor:
            if hasattr(self._monitor, 'stop'):
                self._monitor.stop()
            elif hasattr(self._monitor, 'unschedule_all'):
                self._monitor.unschedule_all()
                self._monitor.stop()
                self._monitor.join(timeout=5.0)
    
    def is_running(self) -> bool:
        if self._monitor is None:
            return False
        if hasattr(self._monitor, 'is_running'):
            return self._monitor.is_running()
        return hasattr(self._monitor, 'is_alive') and self._monitor.is_alive()
    
    def scan_existing_files(self) -> List[str]:
        files = []
        if os.path.exists(self.watch_path):
            for entry in os.scandir(self.watch_path):
                if entry.is_file():
                    files.append(entry.path)
        return files
