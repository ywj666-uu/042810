import os
import yaml
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Rule:
    rule_type: str
    priority: int
    patterns: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    lines_to_read: int = 20
    signatures: List[List[int]] = field(default_factory=list)
    check_date: bool = False


@dataclass
class Category:
    name: str
    description: str
    rules: List[Rule]
    is_default: bool = False


@dataclass
class OrganizerConfig:
    watch_path: str
    output_path: str
    report_format: str
    categories: List[Category]


class ConfigLoader:
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or self._get_default_config_path()
    
    def _get_default_config_path(self) -> str:
        possible_paths = [
            "./config.yaml",
            "./config.yml",
            os.path.join(str(Path.home()), ".file_organizer", "config.yaml"),
            os.path.join(str(Path.home()), ".file_organizer", "config.yml"),
        ]
        for path in possible_paths:
            if os.path.exists(path):
                return path
        return "./config.yaml"
    
    def load(self) -> OrganizerConfig:
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"配置文件不存在: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            raw_config = yaml.safe_load(f)
        
        return self._parse_config(raw_config)
    
    def _parse_config(self, raw_config: Dict[str, Any]) -> OrganizerConfig:
        organizer_section = raw_config.get('file_organizer', {})
        
        categories = []
        for cat_data in raw_config.get('categories', []):
            rules = []
            for rule_data in cat_data.get('rules', []):
                rule = Rule(
                    rule_type=rule_data.get('type', ''),
                    priority=rule_data.get('priority', 1),
                    patterns=rule_data.get('patterns', []),
                    keywords=rule_data.get('keywords', []),
                    lines_to_read=rule_data.get('lines_to_read', 20),
                    signatures=rule_data.get('signatures', []),
                    check_date=rule_data.get('check_date', False)
                )
                rules.append(rule)
            
            category = Category(
                name=cat_data.get('name', ''),
                description=cat_data.get('description', ''),
                rules=rules,
                is_default=cat_data.get('default', False)
            )
            categories.append(category)
        
        return OrganizerConfig(
            watch_path=organizer_section.get('watch_path', '.'),
            output_path=organizer_section.get('output_path', './organized'),
            report_format=organizer_section.get('report_format', 'both'),
            categories=categories
        )
