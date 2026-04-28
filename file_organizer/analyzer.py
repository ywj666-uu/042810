import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime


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


@dataclass
class FileFeatures:
    file_path: str
    file_name: str
    file_size: int
    extension: str
    magic_type: Optional[str] = None
    magic_mime: Optional[str] = None
    text_content: List[str] = field(default_factory=list)
    exif_data: Dict[str, Any] = field(default_factory=dict)
    file_header_bytes: bytes = field(default=b'')


class FileAnalyzer:
    def __init__(self):
        self.max_text_lines = 50
        self.max_text_chars = 10000
        self.header_bytes_to_read = 32
        self._magic = None
        
        if MAGIC_AVAILABLE:
            try:
                self._magic = magic.Magic()
                self._magic_mime = magic.Magic(mime=True)
            except Exception:
                self._magic = None
    
    def analyze(self, file_path: str) -> FileFeatures:
        file_path = os.path.abspath(file_path)
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        if not os.path.isfile(file_path):
            raise ValueError(f"不是文件: {file_path}")
        
        features = FileFeatures(
            file_path=file_path,
            file_name=os.path.basename(file_path),
            file_size=os.path.getsize(file_path),
            extension=self._get_extension(file_path)
        )
        
        features.file_header_bytes = self._read_file_header(file_path)
        
        if MAGIC_AVAILABLE and self._magic:
            try:
                features.magic_type = self._magic.from_file(file_path)
            except Exception:
                pass
            
            try:
                features.magic_mime = self._magic_mime.from_file(file_path)
            except Exception:
                pass
        
        if self._is_likely_text_file(file_path, features):
            features.text_content = self._read_text_lines(file_path)
        
        if self._is_likely_image_file(file_path, features):
            features.exif_data = self._read_exif_data(file_path)
        
        return features
    
    def _get_extension(self, file_path: str) -> str:
        ext = os.path.splitext(file_path)[1].lower()
        return ext[1:] if ext.startswith('.') else ext
    
    def _read_file_header(self, file_path: str) -> bytes:
        try:
            with open(file_path, 'rb') as f:
                return f.read(self.header_bytes_to_read)
        except Exception:
            return b''
    
    def _is_likely_text_file(self, file_path: str, features: FileFeatures) -> bool:
        if features.magic_mime:
            if features.magic_mime.startswith('text/'):
                return True
            if 'text' in features.magic_type.lower() if features.magic_type else False:
                return True
        
        ext = features.extension.lower()
        text_extensions = {
            'txt', 'log', 'csv', 'json', 'xml', 'html', 'htm', 'css', 'js', 'py',
            'java', 'c', 'cpp', 'h', 'hpp', 'go', 'rs', 'swift', 'kt', 'rb', 'php',
            'md', 'rst', 'yaml', 'yml', 'ini', 'cfg', 'conf', 'sh', 'bat', 'ps1',
            'sql', 'vue', 'jsx', 'tsx', 'scss', 'sass', 'less', 'pl', 'pm', 'lua',
            'r', 'm', 'f', 'f90', 'f95', 'coffee', 'ts', 'dart', 'kt', 'kts'
        }
        return ext in text_extensions
    
    def _read_text_lines(self, file_path: str) -> List[str]:
        lines = []
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                char_count = 0
                for _ in range(self.max_text_lines):
                    line = f.readline()
                    if not line:
                        break
                    lines.append(line.strip())
                    char_count += len(line)
                    if char_count > self.max_text_chars:
                        break
        except Exception:
            pass
        return lines
    
    def _is_likely_image_file(self, file_path: str, features: FileFeatures) -> bool:
        if features.magic_mime:
            if features.magic_mime.startswith('image/'):
                return True
        
        if features.magic_type:
            magic_lower = features.magic_type.lower()
            image_keywords = ['jpeg', 'png', 'gif', 'bmp', 'tiff', 'webp', 'icon']
            if any(kw in magic_lower for kw in image_keywords):
                return True
        
        ext = features.extension.lower()
        image_extensions = {'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff', 'webp', 'ico'}
        return ext in image_extensions
    
    def _read_exif_data(self, file_path: str) -> Dict[str, Any]:
        if not PIL_AVAILABLE:
            return {}
        
        try:
            with Image.open(file_path) as img:
                exif_data = {}
                
                if hasattr(img, '_getexif') and img._getexif():
                    exif_raw = img._getexif()
                    for tag_id, value in exif_raw.items():
                        tag = TAGS.get(tag_id, tag_id)
                        exif_data[str(tag)] = str(value)
                
                exif_data['format'] = img.format
                exif_data['size'] = f"{img.width}x{img.height}"
                exif_data['mode'] = img.mode
                
                if 'DateTimeOriginal' in exif_data:
                    exif_data['has_date'] = True
                elif 'DateTime' in exif_data:
                    exif_data['has_date'] = True
                
                return exif_data
        except Exception:
            return {}
    
    def get_file_category_hint(self, features: FileFeatures) -> str:
        if features.magic_mime:
            mime = features.magic_mime.lower()
            if mime.startswith('image/'):
                return '生活照片'
            if mime.startswith('video/'):
                return '视频文件'
            if mime.startswith('audio/'):
                return '音乐音频'
        
        if features.magic_type:
            magic_lower = features.magic_type.lower()
            
            image_keywords = ['jpeg', 'png', 'gif', 'bitmap', 'tiff', 'webp']
            if any(kw in magic_lower for kw in image_keywords):
                return '生活照片'
            
            video_keywords = ['mp4', 'avi', 'mkv', 'quicktime', 'video']
            if any(kw in magic_lower for kw in video_keywords):
                return '视频文件'
            
            audio_keywords = ['mp3', 'flac', 'aac', 'ogg', 'wave', 'audio']
            if any(kw in magic_lower for kw in audio_keywords):
                return '音乐音频'
            
            archive_keywords = ['zip', 'rar', '7-zip', 'gzip', 'tar', 'compressed']
            if any(kw in magic_lower for kw in archive_keywords):
                return '安装包'
            
            exe_keywords = ['pe32', 'ms-dos', 'executable', 'windows']
            if any(kw in magic_lower for kw in exe_keywords):
                return '安装包'
        
        if features.exif_data:
            if features.exif_data.get('has_date'):
                return '生活照片'
        
        if features.text_content:
            code_keywords = ['import', 'def', 'class', 'function', 'const', 'let', 'var', 
                             'package', 'public', 'private', 'protected', 'require', 'from']
            content = ' '.join(features.text_content).lower()
            if any(kw in content for kw in code_keywords):
                return '代码文件'
            
            doc_keywords = ['报告', '报表', '合同', '协议', '项目', '工作', '会议', 
                           '计划', '总结', '预算', 'document', 'report', 'project']
            if any(kw in content for kw in doc_keywords):
                return '工作文档'
        
        ext = features.extension.lower()
        
        document_exts = {'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'pdf'}
        if ext in document_exts:
            return '工作文档'
        
        image_exts = {'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff', 'webp'}
        if ext in image_exts:
            return '生活照片'
        
        archive_exts = {'zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'exe', 'msi'}
        if ext in archive_exts:
            return '安装包'
        
        video_exts = {'mp4', 'avi', 'mkv', 'mov', 'wmv', 'flv', 'webm'}
        if ext in video_exts:
            return '视频文件'
        
        audio_exts = {'mp3', 'wav', 'flac', 'aac', 'ogg', 'wma', 'm4a'}
        if ext in audio_exts:
            return '音乐音频'
        
        code_exts = {'py', 'js', 'ts', 'java', 'c', 'cpp', 'h', 'go', 'rs', 'swift', 
                    'kt', 'rb', 'php', 'html', 'css', 'json', 'xml', 'yaml', 'yml', 'md'}
        if ext in code_exts:
            return '代码文件'
        
        return '其他文件'
