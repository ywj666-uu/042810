import os
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from pathlib import Path
from string import Template

from .classifier import ClassificationLog, ClassificationStats


@dataclass
class ReportData:
    stats: ClassificationStats
    logs: List[ClassificationLog]
    generated_at: datetime
    watch_path: str
    output_path: str


class TerminalReporter:
    def __init__(self):
        self.bar_char = '█'
        self.empty_char = '░'
        self.max_bar_width = 40
    
    def generate(self, report_data: ReportData) -> str:
        lines = []
        
        lines.append(self._generate_header(report_data))
        lines.append("")
        lines.append(self._generate_summary(report_data))
        lines.append("")
        lines.append(self._generate_bar_chart(report_data))
        lines.append("")
        lines.append(self._generate_detailed_log(report_data))
        
        return "\n".join(lines)
    
    def _generate_header(self, report_data: ReportData) -> str:
        title = "智能桌面文件管家 - 分类报表"
        timestamp = report_data.generated_at.strftime("%Y-%m-%d %H:%M:%S")
        
        width = max(len(title) + 4, 60)
        border = "=" * width
        
        lines = [
            border,
            f"  {title}",
            f"  生成时间: {timestamp}",
            f"  监控路径: {report_data.watch_path}",
            f"  输出路径: {report_data.output_path}",
            border
        ]
        return "\n".join(lines)
    
    def _generate_summary(self, report_data: ReportData) -> str:
        stats = report_data.stats
        
        lines = [
            "【统计概览】",
            "-" * 50,
            f"  总文件数: {stats.total_files}",
            f"  成功分类: {stats.successful}",
            f"  分类失败: {stats.failed}",
            f"  成功率: {self._calculate_rate(stats.successful, stats.total_files)}",
            "-" * 50
        ]
        return "\n".join(lines)
    
    def _generate_bar_chart(self, report_data: ReportData) -> str:
        stats = report_data.stats
        
        if not stats.category_counts:
            return "【分类分布】\n暂无分类数据"
        
        max_count = max(stats.category_counts.values()) if stats.category_counts else 1
        
        lines = ["【分类分布】"]
        
        for category, count in sorted(stats.category_counts.items(), key=lambda x: x[1], reverse=True):
            bar_length = int((count / max_count) * self.max_bar_width) if max_count > 0 else 0
            bar = self.bar_char * bar_length + self.empty_char * (self.max_bar_width - bar_length)
            percentage = self._calculate_rate(count, stats.total_files)
            lines.append(f"  [{bar}] {category}: {count} 个 ({percentage})")
        
        return "\n".join(lines)
    
    def _generate_detailed_log(self, report_data: ReportData) -> str:
        lines = ["【详细日志】", "-" * 70]
        
        for log in report_data.logs:
            status = "✓" if log.success else "✗"
            if log.success:
                line = (
                    f"{status} [{log.category}] "
                    f"{log.file_name} -> "
                    f"{os.path.basename(log.destination_path)} "
                    f"(匹配: {log.matched_by})"
                )
            else:
                line = (
                    f"{status} [错误] {log.file_name} "
                    f"- {log.error_message}"
                )
            lines.append(line)
        
        lines.append("-" * 70)
        return "\n".join(lines)
    
    def _calculate_rate(self, part: int, total: int) -> str:
        if total == 0:
            return "0%"
        return f"{(part / total) * 100:.1f}%"


class HTMLReporter:
    def __init__(self):
        self.template = self._get_template()
    
    def _get_template(self) -> str:
        return '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>智能桌面文件管家 - 分类报表</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 16px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        .header {
            background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        .header h1 { font-size: 28px; margin-bottom: 10px; }
        .header .meta { opacity: 0.9; font-size: 14px; }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            padding: 30px;
        }
        .stat-card {
            background: #f8f9fa;
            border-radius: 12px;
            padding: 20px;
            text-align: center;
            border-left: 4px solid #4facfe;
        }
        .stat-card.success { border-left-color: #52c41a; }
        .stat-card.failed { border-left-color: #ff4d4f; }
        .stat-card .value {
            font-size: 36px;
            font-weight: bold;
            color: #333;
        }
        .stat-card .label {
            font-size: 14px;
            color: #666;
            margin-top: 5px;
        }
        .section { padding: 0 30px 30px; }
        .section h2 {
            font-size: 20px;
            color: #333;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #4facfe;
        }
        .chart-container {
            background: #f8f9fa;
            border-radius: 12px;
            padding: 20px;
        }
        .chart-bar {
            display: flex;
            align-items: center;
            margin: 10px 0;
        }
        .chart-label {
            width: 120px;
            font-weight: 500;
            color: #333;
        }
        .chart-bar-inner {
            flex: 1;
            background: #e9ecef;
            border-radius: 4px;
            height: 30px;
            overflow: hidden;
            position: relative;
        }
        .chart-bar-fill {
            height: 100%;
            background: linear-gradient(90deg, #4facfe, #00f2fe);
            border-radius: 4px;
            transition: width 0.5s ease;
        }
        .chart-count {
            position: absolute;
            right: 10px;
            top: 50%;
            transform: translateY(-50%);
            font-weight: bold;
            color: #333;
        }
        .log-table {
            width: 100%;
            border-collapse: collapse;
            background: #f8f9fa;
            border-radius: 12px;
            overflow: hidden;
        }
        .log-table th, .log-table td {
            padding: 15px;
            text-align: left;
            border-bottom: 1px solid #e9ecef;
        }
        .log-table th {
            background: #4facfe;
            color: white;
            font-weight: 500;
        }
        .log-table tr:hover { background: #e9ecef; }
        .status-badge {
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 500;
        }
        .status-success {
            background: #f6ffed;
            color: #52c41a;
            border: 1px solid #b7eb8f;
        }
        .status-failed {
            background: #fff2f0;
            color: #ff4d4f;
            border: 1px solid #ffccc7;
        }
        .magic-info {
            font-size: 11px;
            color: #888;
            margin-top: 4px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📁 智能桌面文件管家 - 分类报表</h1>
            <div class="meta">
                生成时间: $timestamp | 监控路径: $watch_path | 输出路径: $output_path
            </div>
        </div>
        
        <div class="stats-grid">
            <div class="stat-card">
                <div class="value">$total_files</div>
                <div class="label">总文件数</div>
            </div>
            <div class="stat-card success">
                <div class="value">$successful</div>
                <div class="label">成功分类</div>
            </div>
            <div class="stat-card failed">
                <div class="value">$failed</div>
                <div class="label">分类失败</div>
            </div>
            <div class="stat-card">
                <div class="value">$success_rate</div>
                <div class="label">成功率</div>
            </div>
        </div>
        
        <div class="section">
            <h2>📊 分类分布</h2>
            <div class="chart-container">
                $chart_bars
            </div>
        </div>
        
        <div class="section">
            <h2>📝 详细日志</h2>
            <table class="log-table">
                <thead>
                    <tr>
                        <th>状态</th>
                        <th>分类</th>
                        <th>文件名</th>
                        <th>目标位置</th>
                        <th>识别方式</th>
                    </tr>
                </thead>
                <tbody>
                    $log_rows
                </tbody>
            </table>
        </div>
    </div>
</body>
</html>
'''
    
    def generate(self, report_data: ReportData) -> str:
        stats = report_data.stats
        
        total_files = stats.total_files
        successful = stats.successful
        failed = stats.failed
        success_rate = f"{(successful / total_files * 100):.1f}%" if total_files > 0 else "0%"
        
        chart_bars = self._generate_chart_bars(stats.category_counts, total_files)
        log_rows = self._generate_log_rows(report_data.logs)
        
        template = Template(self.template)
        html = template.safe_substitute(
            timestamp=report_data.generated_at.strftime("%Y-%m-%d %H:%M:%S"),
            watch_path=report_data.watch_path,
            output_path=report_data.output_path,
            total_files=total_files,
            successful=successful,
            failed=failed,
            success_rate=success_rate,
            chart_bars=chart_bars,
            log_rows=log_rows
        )
        
        return html
    
    def _generate_chart_bars(self, category_counts: Dict[str, int], total_files: int) -> str:
        if not category_counts:
            return '<p style="text-align:center;color:#666;padding:20px;">暂无分类数据</p>'
        
        max_count = max(category_counts.values()) if category_counts else 1
        bars = []
        
        for category, count in sorted(category_counts.items(), key=lambda x: x[1], reverse=True):
            percentage = (count / max_count) * 100 if max_count > 0 else 0
            bar_html = f'''
            <div class="chart-bar">
                <div class="chart-label">{category}</div>
                <div class="chart-bar-inner">
                    <div class="chart-bar-fill" style="width: {percentage}%;"></div>
                    <div class="chart-count">{count} 个</div>
                </div>
            </div>'''
            bars.append(bar_html)
        
        return '\n'.join(bars)
    
    def _generate_log_rows(self, logs: List[ClassificationLog]) -> str:
        rows = []
        
        for log in logs:
            status_class = "status-success" if log.success else "status-failed"
            status_text = "成功" if log.success else "失败"
            category = log.category
            dest_path = os.path.basename(log.destination_path) if log.destination_path else "-"
            
            magic_info = ""
            if log.magic_type or log.magic_mime:
                magic_parts = []
                if log.magic_mime:
                    magic_parts.append(f"MIME: {log.magic_mime}")
                if log.magic_type:
                    magic_parts.append(f"类型: {log.magic_type[:50]}")
                if magic_parts:
                    magic_info = f'<div class="magic-info">{" | ".join(magic_parts)}</div>'
            
            row = f'''
                <tr>
                    <td><span class="status-badge {status_class}">{status_text}</span></td>
                    <td>{category}</td>
                    <td>
                        {log.file_name}
                        {magic_info}
                    </td>
                    <td>{dest_path}</td>
                    <td>{log.matched_by if log.matched_by else "-"}</td>
                </tr>'''
            rows.append(row)
        
        return '\n'.join(rows)


class ReportGenerator:
    def __init__(self):
        self.terminal_reporter = TerminalReporter()
        self.html_reporter = HTMLReporter()
    
    def generate_report(
        self,
        stats: ClassificationStats,
        watch_path: str,
        output_path: str,
        format_type: str = "both"
    ) -> ReportData:
        report_data = ReportData(
            stats=stats,
            logs=stats.logs,
            generated_at=datetime.now(),
            watch_path=watch_path,
            output_path=output_path
        )
        
        if format_type in ["terminal", "both"]:
            terminal_report = self.terminal_reporter.generate(report_data)
            print(terminal_report)
        
        if format_type in ["html", "both"]:
            html_content = self.html_reporter.generate(report_data)
            report_path = os.path.join(output_path, "report.html")
            os.makedirs(output_path, exist_ok=True)
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            print(f"\nHTML报表已保存到: {report_path}")
        
        return report_data
