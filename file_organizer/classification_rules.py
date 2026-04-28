import os
from typing import Dict, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


MAGIC_AVAILABLE = False
try:
    import magic
    MAGIC_AVAILABLE = True
except ImportError:
    pass


PIL_AVAILABLE = False
try:
    from PIL import Image
    from PIL.ExifTags import TAGS
    PIL_AVAILABLE = True
except ImportError:
    pass


class Category(Enum):
    WORK_DOCUMENTS = "工作文档"
    LIFE_PHOTOS = "生活照片"
    INSTALL_PACKAGES = "安装包"
    VIDEO_FILES = "视频文件"
    AUDIO_FILES = "音乐音频"
    CODE_FILES = "代码文件"
    OTHER_FILES = "其他文件"


@dataclass
class ClassificationRule:
    name: str
    category: Category
    matcher: Callable[['FileMetadata'], bool]
    priority: int = 0
    description: str = ""


@dataclass
class FileMetadata:
    file_path: str
    file_name: str
    file_size: int
    extension: str
    mime_type: Optional[str] = None
    magic_description: Optional[str] = None
    text_content: List[str] = field(default_factory=list)
    exif_data: Dict[str, str] = field(default_factory=dict)
    file_header: bytes = field(default=b'')
    analysis_time: datetime = field(default_factory=datetime.now)


@dataclass
class ClassificationResult:
    file_path: str
    file_name: str
    category: Category
    matched_rule: str
    confidence: int
    destination_path: str
    success: bool
    error_message: str = ""
    metadata: Optional[FileMetadata] = None
    timestamp: datetime = field(default_factory=datetime.now)


class ClassificationEngine:
    def __init__(self):
        self._magic_instance = None
        self._magic_mime_instance = None
        self._rules: List[ClassificationRule] = []
        self._init_magic()
        self._init_default_rules()
    
    def _init_magic(self):
        if MAGIC_AVAILABLE:
            try:
                self._magic_instance = magic.Magic()
                self._magic_mime_instance = magic.Magic(mime=True)
            except Exception:
                self._magic_instance = None
                self._magic_mime_instance = None
    
    def _init_default_rules(self):
        self._rules = [
            ClassificationRule(
                name="图片_MIME",
                category=Category.LIFE_PHOTOS,
                matcher=lambda m: m.mime_type and m.mime_type.startswith("image/"),
                priority=100,
                description="通过 MIME 类型识别图片"
            ),
            ClassificationRule(
                name="图片_EXIF日期",
                category=Category.LIFE_PHOTOS,
                matcher=lambda m: bool(m.exif_data.get('has_date')),
                priority=95,
                description="通过 EXIF 拍摄日期识别生活照片"
            ),
            ClassificationRule(
                name="图片_Magic描述",
                category=Category.LIFE_PHOTOS,
                matcher=lambda m: m.magic_description and any(
                    kw in m.magic_description.lower() 
                    for kw in ['jpeg', 'png', 'gif', 'bitmap', 'tiff', 'webp', 'icon image']
                ),
                priority=90,
                description="通过 magic 描述识别图片"
            ),
            
            ClassificationRule(
                name="视频_MIME",
                category=Category.VIDEO_FILES,
                matcher=lambda m: m.mime_type and m.mime_type.startswith("video/"),
                priority=100,
                description="通过 MIME 类型识别视频"
            ),
            ClassificationRule(
                name="视频_Magic描述",
                category=Category.VIDEO_FILES,
                matcher=lambda m: m.magic_description and any(
                    kw in m.magic_description.lower()
                    for kw in ['mp4', 'avi', 'mkv', 'quicktime', 'video', 'matroska']
                ),
                priority=90,
                description="通过 magic 描述识别视频"
            ),
            
            ClassificationRule(
                name="音频_MIME",
                category=Category.AUDIO_FILES,
                matcher=lambda m: m.mime_type and m.mime_type.startswith("audio/"),
                priority=100,
                description="通过 MIME 类型识别音频"
            ),
            ClassificationRule(
                name="音频_Magic描述",
                category=Category.AUDIO_FILES,
                matcher=lambda m: m.magic_description and any(
                    kw in m.magic_description.lower()
                    for kw in ['mp3', 'flac', 'aac', 'ogg', 'wave', 'audio', 'mpeg audio']
                ),
                priority=90,
                description="通过 magic 描述识别音频"
            ),
            
            ClassificationRule(
                name="安装包_Magic描述",
                category=Category.INSTALL_PACKAGES,
                matcher=lambda m: m.magic_description and any(
                    kw in m.magic_description.lower()
                    for kw in ['zip', 'rar', '7-zip', 'gzip', 'compressed', 'executable', 'pe32', 'ms-dos']
                ),
                priority=90,
                description="通过 magic 描述识别安装包/压缩包"
            ),
            ClassificationRule(
                name="安装包_扩展名",
                category=Category.INSTALL_PACKAGES,
                matcher=lambda m: m.extension.lower() in {
                    'exe', 'msi', 'zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'dmg', 'pkg', 'deb', 'rpm'
                },
                priority=70,
                description="通过扩展名识别安装包"
            ),
            
            ClassificationRule(
                name="代码文件_文本关键词",
                category=Category.CODE_FILES,
                matcher=lambda m: m.text_content and any(
                    self._contains_code_keywords(content)
                    for content in m.text_content
                ),
                priority=85,
                description="通过文本关键词识别代码文件"
            ),
            ClassificationRule(
                name="代码文件_扩展名",
                category=Category.CODE_FILES,
                matcher=lambda m: m.extension.lower() in {
                    'py', 'js', 'ts', 'java', 'c', 'cpp', 'h', 'hpp', 'go', 'rs',
                    'swift', 'kt', 'rb', 'php', 'html', 'css', 'json', 'xml',
                    'yaml', 'yml', 'md', 'sql', 'vue', 'jsx', 'tsx', 'scss',
                    'sass', 'less', 'pl', 'pm', 'lua', 'r', 'sh', 'bat', 'ps1'
                },
                priority=75,
                description="通过扩展名识别代码文件"
            ),
            
            ClassificationRule(
                name="工作文档_文本关键词",
                category=Category.WORK_DOCUMENTS,
                matcher=lambda m: m.text_content and any(
                    self._contains_doc_keywords(content)
                    for content in m.text_content
                ),
                priority=80,
                description="通过文本关键词识别工作文档"
            ),
            ClassificationRule(
                name="工作文档_扩展名",
                category=Category.WORK_DOCUMENTS,
                matcher=lambda m: m.extension.lower() in {
                    'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'pdf'
                },
                priority=70,
                description="通过扩展名识别工作文档"
            ),
            ClassificationRule(
                name="工作文档_Magic描述",
                category=Category.WORK_DOCUMENTS,
                matcher=lambda m: m.magic_description and any(
                    kw in m.magic_description.lower()
                    for kw in ['pdf', 'microsoft word', 'microsoft excel', 'office']
                ),
                priority=85,
                description="通过 magic 描述识别文档"
            ),
        ]
        
        self._rules.sort(key=lambda r: r.priority, reverse=True)
    
    def _contains_code_keywords(self, text: str) -> bool:
        code_keywords = {
            'import', 'from', 'def', 'class', 'function', 'const', 'let', 'var',
            'public', 'private', 'protected', 'static', 'final', 'package',
            'require', 'module', 'export', 'return', 'if', 'else', 'for',
            'while', 'try', 'catch', 'throw', 'new', 'this', 'async', 'await'
        }
        text_lower = text.lower()
        return any(kw in text_lower for kw in code_keywords)
    
    def _contains_doc_keywords(self, text: str) -> bool:
        doc_keywords_zh = {
            '报告', '报表', '合同', '协议', '项目', '工作', '会议',
            '计划', '总结', '预算', '纪要', '汇报', '分析', '规划'
        }
        doc_keywords_en = {
            'report', 'document', 'project', 'meeting', 'summary',
            'budget', 'plan', 'contract', 'agreement', 'analysis'
        }
        text_lower = text.lower()
        has_zh = any(kw in text for kw in doc_keywords_zh)
        has_en = any(kw in text_lower for kw in doc_keywords_en)
        return has_zh or has_en
    
    def add_rule(self, rule: ClassificationRule):
        self._rules.append(rule)
        self._rules.sort(key=lambda r: r.priority, reverse=True)
    
    def analyze_file(self, file_path: str) -> FileMetadata:
        file_path = os.path.abspath(file_path)
        
        if not os.path.exists(file_path) or not os.path.isfile(file_path):
            raise ValueError(f"无效的文件路径: {file_path}")
        
        metadata = FileMetadata(
            file_path=file_path,
            file_name=os.path.basename(file_path),
            file_size=os.path.getsize(file_path),
            extension=self._get_extension(file_path)
        )
        
        if self._magic_instance and self._magic_mime_instance:
            try:
                metadata.magic_description = self._magic_instance.from_file(file_path)
                metadata.mime_type = self._magic_mime_instance.from_file(file_path)
            except Exception:
                pass
        
        if not metadata.magic_description:
            try:
                with open(file_path, 'rb') as f:
                    metadata.file_header = f.read(32)
            except Exception:
                pass
        
        if self._is_likely_text_file(metadata):
            metadata.text_content = self._read_text_lines(file_path)
        
        if self._is_likely_image_file(metadata) and PIL_AVAILABLE:
            metadata.exif_data = self._read_exif_data(file_path)
        
        return metadata
    
    def _get_extension(self, file_path: str) -> str:
        ext = os.path.splitext(file_path)[1].lower()
        return ext[1:] if ext.startswith('.') else ext
    
    def _is_likely_text_file(self, metadata: FileMetadata) -> bool:
        if metadata.mime_type:
            if metadata.mime_type.startswith('text/'):
                return True
            if metadata.mime_type in {
                'application/json', 'application/javascript',
                'application/xml', 'application/x-httpd-php'
            }:
                return True
        
        if metadata.magic_description:
            magic_lower = metadata.magic_description.lower()
            if 'text' in magic_lower and 'executable' not in magic_lower:
                return True
        
        text_extensions = {
            'txt', 'log', 'csv', 'json', 'xml', 'html', 'htm', 'css', 'js', 'py',
            'java', 'c', 'cpp', 'h', 'hpp', 'go', 'rs', 'swift', 'kt', 'rb', 'php',
            'md', 'rst', 'yaml', 'yml', 'ini', 'cfg', 'conf', 'sh', 'bat', 'ps1',
            'sql', 'vue', 'jsx', 'tsx', 'scss', 'sass', 'less', 'pl', 'pm', 'lua',
            'r', 'm', 'ts', 'dart'
        }
        return metadata.extension.lower() in text_extensions
    
    def _read_text_lines(self, file_path: str, max_lines: int = 30, max_chars: int = 5000) -> List[str]:
        lines = []
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                char_count = 0
                for _ in range(max_lines):
                    line = f.readline()
                    if not line:
                        break
                    stripped = line.strip()
                    if stripped:
                        lines.append(stripped)
                    char_count += len(line)
                    if char_count > max_chars:
                        break
        except Exception:
            pass
        return lines
    
    def _is_likely_image_file(self, metadata: FileMetadata) -> bool:
        if metadata.mime_type and metadata.mime_type.startswith('image/'):
            return True
        
        if metadata.magic_description:
            magic_lower = metadata.magic_description.lower()
            image_keywords = ['jpeg', 'png', 'gif', 'bitmap', 'tiff', 'webp', 'icon image']
            if any(kw in magic_lower for kw in image_keywords):
                return True
        
        image_extensions = {'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff', 'webp', 'ico'}
        return metadata.extension.lower() in image_extensions
    
    def _read_exif_data(self, file_path: str) -> Dict[str, str]:
        exif_data = {}
        try:
            with Image.open(file_path) as img:
                if hasattr(img, '_getexif') and img._getexif():
                    exif_raw = img._getexif()
                    for tag_id, value in exif_raw.items():
                        tag = TAGS.get(tag_id, tag_id)
                        exif_data[str(tag)] = str(value)
                
                exif_data['format'] = img.format
                exif_data['size'] = f"{img.width}x{img.height}"
                
                date_tags = ['DateTime', 'DateTimeOriginal', 'DateTimeDigitized']
                if any(tag in exif_data for tag in date_tags):
                    exif_data['has_date'] = True
        except Exception:
            pass
        return exif_data
    
    def classify(self, file_path: str) -> Tuple[Category, str, int, Optional[FileMetadata]]:
        try:
            metadata = self.analyze_file(file_path)
        except Exception as e:
            return Category.OTHER_FILES, f"分析失败: {e}", 0, None
        
        for rule in self._rules:
            try:
                if rule.matcher(metadata):
                    return rule.category, rule.name, rule.priority, metadata
            except Exception:
                continue
        
        return Category.OTHER_FILES, "默认分类", 0, metadata
