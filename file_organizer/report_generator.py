import os
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from pathlib import Path
from string import Template


MATPLOTLIB_AVAILABLE = False
try:
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use('Agg')
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    pass


from .monitor import SessionStats, LogEntry


class TerminalReporter:
    def __init__(self):
        self.bar_char = '█'
        self.empty_char = '░'
        self.max_bar_width = 45
    
    def generate(self, stats: SessionStats) -> str:
        lines = []
        
        lines.append(self._generate_header(stats))
        lines.append("")
        lines.append(self._generate_summary(stats))
        lines.append("")
        lines.append(self._generate_bar_chart(stats))
        lines.append("")
        lines.append(self._generate_detailed_log(stats))
        
        return "\n".join(lines)
    
    def _generate_header(self, stats: SessionStats) -> str:
        title = "智能桌面文件管家 - 分类报表"
        border = "=" * 60
        
        lines = [
            border,
            f"  {title}",
            f"  会话ID: {stats.session_id}",
            f"  开始时间: {stats.start_time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"  结束时间: {stats.end_time.strftime('%Y-%m-%d %H:%M:%S') if stats.end_time else '运行中'}",
            border
        ]
        return "\n".join(lines)
    
    def _generate_summary(self, stats: SessionStats) -> str:
        success_rate = self._calculate_rate(stats.successful, stats.total_files)
        
        lines = [
            "【统计概览】",
            "-" * 50,
            f"  总文件数: {stats.total_files}",
            f"  成功分类: {stats.successful}",
            f"  分类失败: {stats.failed}",
            f"  成功率: {success_rate}",
            "-" * 50
        ]
        return "\n".join(lines)
    
    def _generate_bar_chart(self, stats: SessionStats) -> str:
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
    
    def _generate_detailed_log(self, stats: SessionStats) -> str:
        lines = ["【详细日志】", "-" * 70]
        
        for log in stats.logs:
            status = "✓" if log.success else "✗"
            if log.success:
                line = (
                    f"{status} [{log.category}] "
                    f"{log.file_name} -> "
                    f"{os.path.basename(log.destination_path)} "
                    f"(规则: {log.matched_rule})"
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
        .stat-card.rate { border-left-color: #faad14; }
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
            font-family: 'Consolas', monospace;
        }
        .chart-image-container {
            text-align: center;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 12px;
        }
        .chart-image-container img {
            max-width: 100%;
            border-radius: 8px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📁 智能桌面文件管家 - 分类报表</h1>
            <div class="meta">
                会话ID: $session_id | 开始时间: $start_time | 结束时间: $end_time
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
            <div class="stat-card rate">
                <div class="value">$success_rate</div>
                <div class="label">成功率</div>
            </div>
        </div>
        
        $chart_section
        
        <div class="section">
            <h2>📝 详细日志</h2>
            <table class="log-table">
                <thead>
                    <tr>
                        <th>状态</th>
                        <th>分类</th>
                        <th>文件名</th>
                        <th>目标位置</th>
                        <th>匹配规则</th>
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
    
    def generate(self, stats: SessionStats, chart_image_path: Optional[str] = None) -> str:
        success_rate = f"{(stats.successful / stats.total_files * 100):.1f}%" if stats.total_files > 0 else "0%"
        
        chart_section = self._generate_chart_section(stats, chart_image_path)
        log_rows = self._generate_log_rows(stats.logs)
        
        template = Template(self.template)
        html = template.safe_substitute(
            session_id=stats.session_id,
            start_time=stats.start_time.strftime("%Y-%m-%d %H:%M:%S"),
            end_time=stats.end_time.strftime("%Y-%m-%d %H:%M:%S") if stats.end_time else "运行中",
            total_files=stats.total_files,
            successful=stats.successful,
            failed=stats.failed,
            success_rate=success_rate,
            chart_section=chart_section,
            log_rows=log_rows
        )
        
        return html
    
    def _generate_chart_section(self, stats: SessionStats, chart_image_path: Optional[str]) -> str:
        if chart_image_path and os.path.exists(chart_image_path):
            return f'''
        <div class="section">
            <h2>📊 分类分布</h2>
            <div class="chart-image-container">
                <img src="{os.path.basename(chart_image_path)}" alt="分类分布图">
            </div>
        </div>'''
        
        if not stats.category_counts:
            return '''
        <div class="section">
            <h2>📊 分类分布</h2>
            <div class="chart-container">
                <p style="text-align:center;color:#666;padding:20px;">暂无分类数据</p>
            </div>
        </div>'''
        
        max_count = max(stats.category_counts.values()) if stats.category_counts else 1
        chart_bars = []
        
        for category, count in sorted(stats.category_counts.items(), key=lambda x: x[1], reverse=True):
            percentage = (count / max_count) * 100 if max_count > 0 else 0
            bar_html = f'''
            <div class="chart-bar">
                <div class="chart-label">{category}</div>
                <div class="chart-bar-inner">
                    <div class="chart-bar-fill" style="width: {percentage}%;"></div>
                    <div class="chart-count">{count} 个</div>
                </div>
            </div>'''
            chart_bars.append(bar_html)
        
        return f'''
        <div class="section">
            <h2>📊 分类分布</h2>
            <div class="chart-container">
                {''.join(chart_bars)}
            </div>
        </div>'''
    
    def _generate_log_rows(self, logs: List[LogEntry]) -> str:
        rows = []
        
        for log in logs:
            status_class = "status-success" if log.success else "status-failed"
            status_text = "成功" if log.success else "失败"
            category = log.category
            dest_path = os.path.basename(log.destination_path) if log.destination_path else "-"
            
            magic_info = ""
            if log.magic_description or log.mime_type:
                magic_parts = []
                if log.mime_type:
                    magic_parts.append(f"MIME: {log.mime_type}")
                if log.magic_description:
                    magic_parts.append(f"类型: {log.magic_description[:60]}")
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
                    <td>{log.matched_rule if log.matched_rule else "-"}</td>
                </tr>'''
            rows.append(row)
        
        return '\n'.join(rows)


class MatplotlibChartGenerator:
    def __init__(self):
        self.available = MATPLOTLIB_AVAILABLE
    
    def generate_pie_chart(
        self,
        stats: SessionStats,
        output_path: str
    ) -> Optional[str]:
        if not self.available:
            return None
        
        if not stats.category_counts:
            return None
        
        try:
            categories = list(stats.category_counts.keys())
            counts = list(stats.category_counts.values())
            
            colors = plt.cm.Set3(range(len(categories)))
            
            fig, ax = plt.subplots(figsize=(10, 8))
            
            wedges, texts, autotexts = ax.pie(
                counts,
                labels=categories,
                autopct='%1.1f%%',
                startangle=90,
                colors=colors,
                textprops={'fontsize': 12}
            )
            
            ax.set_title('文件分类分布', fontsize=16, fontweight='bold', pad=20)
            ax.axis('equal')
            
            total_count = sum(counts)
            plt.figtext(
                0.5, 0.01,
                f'总文件数: {total_count} | 会话ID: {stats.session_id}',
                ha='center', fontsize=10, color='gray'
            )
            
            chart_path = os.path.join(output_path, 'category_chart.png')
            plt.savefig(chart_path, dpi=150, bbox_inches='tight', facecolor='white')
            plt.close(fig)
            
            return chart_path
            
        except Exception as e:
            print(f"生成图表时出错: {e}")
            return None


class ReportGenerator:
    def __init__(self):
        self.terminal_reporter = TerminalReporter()
        self.html_reporter = HTMLReporter()
        self.chart_generator = MatplotlibChartGenerator()
    
    def generate(
        self,
        stats: SessionStats,
        output_path: str,
        format_type: str = "both",
        generate_chart: bool = True
    ) -> Dict[str, str]:
        results = {}
        
        if format_type in ["terminal", "both"]:
            terminal_report = self.terminal_reporter.generate(stats)
            print(terminal_report)
            results['terminal'] = "已输出"
        
        chart_image_path = None
        if generate_chart and self.chart_generator.available:
            chart_image_path = self.chart_generator.generate_pie_chart(stats, output_path)
            if chart_image_path:
                print(f"\n📊 分类图表已保存到: {chart_image_path}")
                results['chart'] = chart_image_path
        
        if format_type in ["html", "both"]:
            html_content = self.html_reporter.generate(stats, chart_image_path)
            report_path = os.path.join(output_path, "report.html")
            os.makedirs(output_path, exist_ok=True)
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            print(f"\n🌐 HTML报表已保存到: {report_path}")
            results['html'] = report_path
        
        return results
