import os
import shutil
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from pathlib import Path

from .config import OrganizerConfig, Category, Rule
from .analyzer import FileAnalyzer, FileFeatures


@dataclass
class ClassificationResult:
    file_path: str
    original_name: str
    category_name: str
    matched_rule_type: str
    confidence: int
    destination_path: str
    timestamp: datetime = field(default_factory=datetime.now)
    success: bool = True
    error_message: str = ""


@dataclass
class ClassificationStats:
    total_files: int = 0
    successful: int = 0
    failed: int = 0
    category_counts: Dict[str, int] = field(default_factory=dict)


class FileClassifier:
    def __init__(self, config: OrganizerConfig):
        self.config = config
        self.analyzer = FileAnalyzer()
        self.results: List[ClassificationResult] = []
        self.stats = ClassificationStats()
    
    def classify_and_move(self, file_path: str) -> ClassificationResult:
        self.stats.total_files += 1
        
        try:
            features = self.analyzer.analyze(file_path)
            
            category, rule_type, confidence = self._classify_file(features)
            
            dest_dir = os.path.join(self.config.output_path, category.name)
            os.makedirs(dest_dir, exist_ok=True)
            
            dest_path = self._get_unique_destination(dest_dir, features.file_name)
            
            shutil.move(file_path, dest_path)
            
            result = ClassificationResult(
                file_path=file_path,
                original_name=features.file_name,
                category_name=category.name,
                matched_rule_type=rule_type,
                confidence=confidence,
                destination_path=dest_path,
                success=True
            )
            
            self.results.append(result)
            self.stats.successful += 1
            
            if category.name not in self.stats.category_counts:
                self.stats.category_counts[category.name] = 0
            self.stats.category_counts[category.name] += 1
            
            return result
            
        except Exception as e:
            result = ClassificationResult(
                file_path=file_path,
                original_name=os.path.basename(file_path),
                category_name="错误",
                matched_rule_type="",
                confidence=0,
                destination_path="",
                success=False,
                error_message=str(e)
            )
            self.results.append(result)
            self.stats.failed += 1
            return result
    
    def _classify_file(self, features: FileFeatures) -> Tuple[Category, str, int]:
        default_category = None
        best_match = None
        best_confidence = -1
        best_rule_type = ""
        
        for category in self.config.categories:
            if category.is_default:
                default_category = category
                continue
            
            for rule in sorted(category.rules, key=lambda r: r.priority, reverse=True):
                matched = False
                rule_type = rule.rule_type
                
                if rule.rule_type == "extension":
                    matched = self.analyzer.check_extension(features, rule.patterns)
                elif rule.rule_type == "text_keywords":
                    matched = self.analyzer.check_text_keywords(features, rule.keywords, rule.lines_to_read)
                elif rule.rule_type == "file_header":
                    matched = self.analyzer.check_file_header(features, rule.signatures)
                elif rule.rule_type == "exif":
                    matched = self.analyzer.check_exif(features, rule.check_date)
                
                if matched:
                    confidence = rule.priority * 10
                    if confidence > best_confidence:
                        best_confidence = confidence
                        best_match = category
                        best_rule_type = rule_type
        
        if best_match:
            return best_match, best_rule_type, best_confidence
        
        if default_category:
            return default_category, "default", 0
        
        raise ValueError("没有找到匹配的分类，且没有配置默认分类")
    
    def _get_unique_destination(self, dest_dir: str, file_name: str) -> str:
        base_name, extension = os.path.splitext(file_name)
        dest_path = os.path.join(dest_dir, file_name)
        
        counter = 1
        while os.path.exists(dest_path):
            new_name = f"{base_name}_{counter}{extension}"
            dest_path = os.path.join(dest_dir, new_name)
            counter += 1
        
        return dest_path
    
    def get_results(self) -> List[ClassificationResult]:
        return self.results
    
    def get_stats(self) -> ClassificationStats:
        return self.stats
    
    def reset(self):
        self.results = []
        self.stats = ClassificationStats()
