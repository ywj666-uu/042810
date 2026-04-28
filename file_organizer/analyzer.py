import os
import mimetypes
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass, field


try:
    from PIL import Image
    from PIL.ExifTags import TAGS
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


@dataclass
class FileFeatures:
    file_path: str
    file_name: str
    file_size: int
    extension: str
    mime_type: Optional[str] = None
    text_content: List[str] = field(default_factory=list)
    exif_data: Dict[str, Any] = field(default_factory=dict)
    file_header_bytes: bytes = field(default=b'')


class FileAnalyzer:
    def __init__(self):
        self.max_text_lines = 50
        self.max_text_chars = 10000
        self.header_bytes_to_read = 32
    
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
            extension=self._get_extension(file_path),
            mime_type=mimetypes.guess_type(file_path)[0]
        )
        
        features.file_header_bytes = self._read_file_header(file_path)
        
        if self._is_text_file(file_path):
            features.text_content = self._read_text_lines(file_path)
        
        if self._is_image_file(file_path, features.extension):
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
    
    def _is_text_file(self, file_path: str) -> bool:
        ext = self._get_extension(file_path)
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
    
    def _is_image_file(self, file_path: str, extension: str) -> bool:
        image_extensions = {'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff', 'webp', 'ico'}
        return extension.lower() in image_extensions
    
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
                
                return exif_data
        except Exception:
            return {}
    
    def check_extension(self, features: FileFeatures, patterns: List[str]) -> bool:
        return features.extension.lower() in [p.lower() for p in patterns]
    
    def check_text_keywords(self, features: FileFeatures, keywords: List[str], lines_to_read: int = 20) -> bool:
        if not features.text_content:
            return False
        
        content = ' '.join(features.text_content[:lines_to_read]).lower()
        return any(keyword.lower() in content for keyword in keywords)
    
    def check_file_header(self, features: FileFeatures, signatures: List[List[int]]) -> bool:
        if not features.file_header_bytes:
            return False
        
        for signature in signatures:
            sig_bytes = bytes(signature)
            if features.file_header_bytes.startswith(sig_bytes):
                return True
        return False
    
    def check_exif(self, features: FileFeatures, check_date: bool = True) -> bool:
        if not features.exif_data:
            return False
        
        if check_date:
            date_tags = ['DateTime', 'DateTimeOriginal', 'DateTimeDigitized']
            for tag in date_tags:
                if tag in features.exif_data:
                    return True
        
        return bool(features.exif_data.get('format'))
