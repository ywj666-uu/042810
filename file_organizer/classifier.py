import os
import shutil
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from pathlib import Path

from .analyzer import FileAnalyzer, FileFeatures


@dataclass
class ClassificationLog:
    timestamp: datetime
    file_path: str
    file_name: str
    file_size: int
    category: str
    magic_type: Optional[str]
    magic_mime: Optional[str]
    destination_path: str
    success: bool
    error_message: str = ""
    matched_by: str = ""


@dataclass
class ClassificationStats:
    total_files: int = 0
    successful: int = 0
    failed: int = 0
    category_counts: Dict[str, int] = field(default_factory=dict)
    logs: List[ClassificationLog] = field(default_factory=list)


class FileClassifier:
    def __init__(self, output_path: str):
        self.output_path = os.path.abspath(output_path)
        self.analyzer = FileAnalyzer()
        self.stats = ClassificationStats()
    
    def classify_and_move(self, file_path: str) -> ClassificationLog:
        file_path = os.path.abspath(file_path)
        file_name = os.path.basename(file_path)
        file_size = 0
        
        self.stats.total_files += 1
        
        try:
            if not os.path.exists(file_path):
                return self._create_failed_log(
                    file_path, file_name, 0, "文件不存在"
                )
            
            if not os.path.isfile(file_path):
                return self._create_failed_log(
                    file_path, file_name, 0, "不是文件"
                )
            
            file_size = os.path.getsize(file_path)
            
            features = self.analyzer.analyze(file_path)
            
            category = self._determine_category(features)
            
            matched_by = self._get_match_source(features)
            
            dest_dir = os.path.join(self.output_path, category)
            os.makedirs(dest_dir, exist_ok=True)
            
            dest_path = self._get_unique_destination(dest_dir, file_name)
            
            shutil.move(file_path, dest_path)
            
            log = ClassificationLog(
                timestamp=datetime.now(),
                file_path=file_path,
                file_name=file_name,
                file_size=file_size,
                category=category,
                magic_type=features.magic_type,
                magic_mime=features.magic_mime,
                destination_path=dest_path,
                success=True,
                matched_by=matched_by
            )
            
            self.stats.successful += 1
            self.stats.logs.append(log)
            
            if category not in self.stats.category_counts:
                self.stats.category_counts[category] = 0
            self.stats.category_counts[category] += 1
            
            return log
            
        except Exception as e:
            log = self._create_failed_log(
                file_path, file_name, file_size, str(e)
            )
            self.stats.failed += 1
            self.stats.logs.append(log)
            return log
    
    def _determine_category(self, features: FileFeatures) -> str:
        return self.analyzer.get_file_category_hint(features)
    
    def _get_match_source(self, features: FileFeatures) -> str:
        sources = []
        
        if features.magic_mime:
            sources.append(f"mime:{features.magic_mime}")
        
        if features.magic_type:
            sources.append(f"magic:{features.magic_type[:30]}")
        
        if features.exif_data:
            sources.append("exif")
        
        if features.text_content:
            sources.append("text")
        
        if not sources:
            sources.append("extension")
        
        return " | ".join(sources)
    
    def _create_failed_log(
        self, file_path: str, file_name: str, file_size: int, error: str
    ) -> ClassificationLog:
        return ClassificationLog(
            timestamp=datetime.now(),
            file_path=file_path,
            file_name=file_name,
            file_size=file_size,
            category="错误",
            magic_type=None,
            magic_mime=None,
            destination_path="",
            success=False,
            error_message=error,
            matched_by=""
        )
    
    def _get_unique_destination(self, dest_dir: str, file_name: str) -> str:
        base_name, extension = os.path.splitext(file_name)
        dest_path = os.path.join(dest_dir, file_name)
        
        counter = 1
        while os.path.exists(dest_path):
            new_name = f"{base_name}_{counter}{extension}"
            dest_path = os.path.join(dest_dir, new_name)
            counter += 1
        
        return dest_path
    
    def get_stats(self) -> ClassificationStats:
        return self.stats
    
    def get_logs(self) -> List[ClassificationLog]:
        return self.stats.logs
    
    def reset(self):
        self.stats = ClassificationStats()
