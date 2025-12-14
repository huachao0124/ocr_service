"""
Chart Generator - 生成测试结果可视化图表
"""

import os
import json
from typing import Dict, List, Any, Optional
from datetime import datetime

try:
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    import numpy as np
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    print("Warning: matplotlib not installed. Charts will not be generated.")


class ChartGenerator:
    """测试图表生成器"""
    
    def __init__(self, output_dir: str = "tests/results/charts"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        if HAS_MATPLOTLIB:
            # 设置中文字体（如果可用）
            plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial']
            plt.rcParams['axes.unicode_minus'] = False
            plt.style.use('seaborn-v0_8-whitegrid')
    
    def generate_load_test_chart(self, results: Dict[str, Any], filename: str = "load_test_analysis.png") -> Optional[str]:
        """生成负载测试图表"""
        if not HAS_MATPLOTLIB:
            return None
            
        filepath = os.path.join(self.output_dir, filename)
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Load Test Analysis', fontsize=16, fontweight='bold')
        
        # 1. 响应时间分布（按阶段）
        ax1 = axes[0, 0]
        phase_summaries = results.get('phase_summaries', {})
        if phase_summaries:
            phases = list(phase_summaries.keys())
            metrics = ['avg_response_time', 'p95_response_time', 'p99_response_time']
            x = np.arange(len(phases))
            width = 0.25
            
            for i, metric in enumerate(metrics):
                values = [phase_summaries[p].get(metric, 0) for p in phases]
                label = metric.replace('_', ' ').replace('response time', '').strip().upper()
                ax1.bar(x + i * width, values, width, label=label)
            
            ax1.set_xlabel('Phase')
            ax1.set_ylabel('Response Time (ms)')
            ax1.set_title('Response Time by Phase')
            ax1.set_xticks(x + width)
            ax1.set_xticklabels(phases, rotation=45, ha='right')
            ax1.legend()
        
        # 2. 响应时间趋势
        ax2 = axes[0, 1]
        raw_results = results.get('results', [])
        if raw_results:
            times = [r.get('response_time_ms', 0) for r in raw_results if r.get('success', False)]
            if times:
                ax2.plot(times, alpha=0.5, linewidth=0.5, label='Response Time')
                # 移动平均
                window = min(20, len(times) // 10) or 1
                moving_avg = np.convolve(times, np.ones(window)/window, mode='valid')
                ax2.plot(range(window-1, len(times)), moving_avg, 'r-', linewidth=2, label=f'Moving Avg ({window})')
                ax2.set_xlabel('Request Number')
                ax2.set_ylabel('Response Time (ms)')
                ax2.set_title('Response Time Trend')
                ax2.legend()
        
        # 3. 成功率（按阶段）
        ax3 = axes[1, 0]
        if phase_summaries:
            phases = list(phase_summaries.keys())
            success_rates = [phase_summaries[p].get('success_rate', 0) for p in phases]
            colors = ['green' if r >= 99 else 'orange' if r >= 95 else 'red' for r in success_rates]
            bars = ax3.bar(phases, success_rates, color=colors)
            ax3.set_xlabel('Phase')
            ax3.set_ylabel('Success Rate (%)')
            ax3.set_title('Success Rate by Phase')
            ax3.set_ylim(0, 105)
            ax3.axhline(y=99, color='green', linestyle='--', alpha=0.5, label='99% target')
            
            # 添加数值标签
            for bar, rate in zip(bars, success_rates):
                ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
                        f'{rate:.1f}%', ha='center', va='bottom', fontsize=9)
        
        # 4. 响应时间分布直方图
        ax4 = axes[1, 1]
        if raw_results:
            times = [r.get('response_time_ms', 0) for r in raw_results if r.get('success', False)]
            if times:
                ax4.hist(times, bins=50, edgecolor='black', alpha=0.7)
                ax4.axvline(x=np.mean(times), color='r', linestyle='--', label=f'Mean: {np.mean(times):.0f}ms')
                ax4.axvline(x=np.percentile(times, 95), color='orange', linestyle='--', label=f'P95: {np.percentile(times, 95):.0f}ms')
                ax4.set_xlabel('Response Time (ms)')
                ax4.set_ylabel('Frequency')
                ax4.set_title('Response Time Distribution')
                ax4.legend()
        
        plt.tight_layout()
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"[Chart] Load test chart saved to: {filepath}")
        return filepath
    
    def generate_latency_chart(self, results: Dict[str, Any], filename: str = "latency_test_analysis.png") -> Optional[str]:
        """生成延迟测试图表"""
        if not HAS_MATPLOTLIB:
            return None
            
        filepath = os.path.join(self.output_dir, filename)
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Latency Test Analysis', fontsize=16, fontweight='bold')
        
        summary = results.get('summary', {})
        breakdown = results.get('breakdown', {})
        raw_results = results.get('results', [])
        
        # 1. 延迟分布饼图
        ax1 = axes[0, 0]
        if breakdown:
            labels = list(breakdown.keys())
            sizes = list(breakdown.values())
            colors = plt.cm.Set3(np.linspace(0, 1, len(labels)))
            explode = [0.05] * len(labels)
            
            ax1.pie(sizes, explode=explode, labels=labels, colors=colors, autopct='%1.1f%%',
                   shadow=True, startangle=90)
            ax1.set_title('Latency Breakdown')
        
        # 2. 百分位数对比
        ax2 = axes[0, 1]
        if summary:
            percentiles = ['min', 'P50', 'avg', 'P95', 'P99', 'max']
            values = [
                summary.get('min_response_time', 0),
                summary.get('median_response_time', 0),
                summary.get('avg_response_time', 0),
                summary.get('p95_response_time', 0),
                summary.get('p99_response_time', 0),
                summary.get('max_response_time', 0)
            ]
            colors = ['green', 'blue', 'blue', 'orange', 'red', 'darkred']
            bars = ax2.bar(percentiles, values, color=colors)
            ax2.set_xlabel('Percentile')
            ax2.set_ylabel('Latency (ms)')
            ax2.set_title('Latency Percentiles')
            
            for bar, val in zip(bars, values):
                ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 5,
                        f'{val:.0f}', ha='center', va='bottom', fontsize=9)
        
        # 3. 延迟趋势
        ax3 = axes[1, 0]
        if raw_results:
            times = [r.get('response_time_ms', 0) for r in raw_results]
            ax3.plot(times, 'b-', alpha=0.7, linewidth=1)
            ax3.fill_between(range(len(times)), times, alpha=0.3)
            ax3.set_xlabel('Request Number')
            ax3.set_ylabel('Latency (ms)')
            ax3.set_title('Latency Over Time')
            
            # 添加趋势线
            z = np.polyfit(range(len(times)), times, 1)
            p = np.poly1d(z)
            ax3.plot(range(len(times)), p(range(len(times))), 'r--', label='Trend')
            ax3.legend()
        
        # 4. 延迟组成堆叠图
        ax4 = axes[1, 1]
        if breakdown:
            categories = list(breakdown.keys())
            values = list(breakdown.values())
            
            colors = plt.cm.Pastel1(np.linspace(0, 1, len(categories)))
            bottom = 0
            for cat, val, color in zip(categories, values, colors):
                ax4.bar(['Total Latency'], [val], bottom=[bottom], label=cat, color=color)
                bottom += val
            
            ax4.set_ylabel('Time (ms)')
            ax4.set_title('Latency Stack')
            ax4.legend(loc='upper right', bbox_to_anchor=(1.3, 1))
        
        plt.tight_layout()
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"[Chart] Latency chart saved to: {filepath}")
        return filepath
    
    def generate_availability_chart(self, results: Dict[str, Any], filename: str = "availability_test_analysis.png") -> Optional[str]:
        """生成可用性测试图表"""
        if not HAS_MATPLOTLIB:
            return None
            
        filepath = os.path.join(self.output_dir, filename)
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle('Availability Test Analysis', fontsize=16, fontweight='bold')
        
        summary = results.get('summary', {})
        raw_results = results.get('results', [])
        downtime_periods = results.get('downtime_periods', [])
        
        # 1. 可用性仪表盘
        ax1 = axes[0, 0]
        uptime = summary.get('uptime_percentage', 100)
        colors = ['green' if uptime >= 99.9 else 'orange' if uptime >= 99 else 'red', 'lightgray']
        ax1.pie([uptime, 100-uptime], colors=colors, startangle=90,
               wedgeprops=dict(width=0.3))
        ax1.text(0, 0, f'{uptime:.2f}%\nUptime', ha='center', va='center', fontsize=16, fontweight='bold')
        ax1.set_title('Service Availability')
        
        # 2. 健康检查时间线
        ax2 = axes[0, 1]
        if raw_results:
            successes = [1 if r.get('success', False) else 0 for r in raw_results]
            colors = ['green' if s else 'red' for s in successes]
            ax2.scatter(range(len(successes)), successes, c=colors, s=20, alpha=0.7)
            ax2.set_xlabel('Check Number')
            ax2.set_ylabel('Status (1=Up, 0=Down)')
            ax2.set_title('Health Check Timeline')
            ax2.set_yticks([0, 1])
            ax2.set_yticklabels(['Down', 'Up'])
        
        # 3. 响应时间趋势
        ax3 = axes[1, 0]
        if raw_results:
            times = [r.get('response_time_ms', 0) for r in raw_results if r.get('success', False)]
            if times:
                ax3.plot(times, 'b-', alpha=0.7)
                ax3.axhline(y=np.mean(times), color='r', linestyle='--', label=f'Avg: {np.mean(times):.0f}ms')
                ax3.set_xlabel('Check Number')
                ax3.set_ylabel('Response Time (ms)')
                ax3.set_title('Response Time During Monitoring')
                ax3.legend()
        
        # 4. SLA 合规性
        ax4 = axes[1, 1]
        sla_target = 99.9
        actual = uptime
        
        categories = ['Target SLA', 'Actual Uptime']
        values = [sla_target, actual]
        colors = ['blue', 'green' if actual >= sla_target else 'red']
        
        bars = ax4.bar(categories, values, color=colors)
        ax4.set_ylabel('Percentage (%)')
        ax4.set_title('SLA Compliance')
        ax4.set_ylim(98, 100.5)
        ax4.axhline(y=sla_target, color='blue', linestyle='--', alpha=0.5)
        
        for bar, val in zip(bars, values):
            ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.05,
                    f'{val:.2f}%', ha='center', va='bottom', fontsize=11, fontweight='bold')
        
        # 添加合规状态文字
        status = "✓ COMPLIANT" if actual >= sla_target else "✗ NON-COMPLIANT"
        status_color = 'green' if actual >= sla_target else 'red'
        ax4.text(0.5, 0.95, status, transform=ax4.transAxes, ha='center',
                fontsize=14, fontweight='bold', color=status_color)
        
        plt.tight_layout()
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"[Chart] Availability chart saved to: {filepath}")
        return filepath
    
    def generate_cost_chart(self, results: Dict[str, Any], filename: str = "cost_analysis.png") -> Optional[str]:
        """生成成本分析图表"""
        if not HAS_MATPLOTLIB:
            return None
            
        filepath = os.path.join(self.output_dir, filename)
        
        fig, axes = plt.subplots(1, 2, figsize=(12, 5))
        fig.suptitle('Cost Analysis', fontsize=16, fontweight='bold')
        
        breakdown = results.get('breakdown', {})
        
        # 1. 成本构成饼图
        ax1 = axes[0]
        if breakdown:
            labels = list(breakdown.keys())
            sizes = list(breakdown.values())
            colors = plt.cm.Pastel2(np.linspace(0, 1, len(labels)))
            
            ax1.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%',
                   shadow=True, startangle=90)
            ax1.set_title('Monthly Cost Breakdown')
        
        # 2. 成本效率
        ax2 = axes[1]
        monthly_cost = results.get('monthly_total', 0)
        cost_per_request = results.get('cost_per_request', 0)
        cost_per_1000 = results.get('cost_per_1000_requests', 0)
        
        metrics = ['Monthly Total\n(CNY)', 'Per Request\n(CNY)', 'Per 1000 Req\n(CNY)']
        values = [monthly_cost, cost_per_request * 1000, cost_per_1000]  # 放大 per request 便于显示
        
        bars = ax2.bar(metrics, values, color=['steelblue', 'coral', 'seagreen'])
        ax2.set_ylabel('Cost (CNY)')
        ax2.set_title('Cost Metrics')
        
        # 添加数值标签
        labels_text = [f'¥{monthly_cost:.2f}', f'¥{cost_per_request:.6f}', f'¥{cost_per_1000:.4f}']
        for bar, label in zip(bars, labels_text):
            ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                    label, ha='center', va='bottom', fontsize=10, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        
        print(f"[Chart] Cost chart saved to: {filepath}")
        return filepath
    
    def generate_all_charts(self, all_results: Dict[str, Any]) -> Dict[str, str]:
        """生成所有图表"""
        charts = {}
        
        if 'load_test' in all_results:
            chart_path = self.generate_load_test_chart(all_results['load_test'])
            if chart_path:
                charts['load_test'] = chart_path
                
        if 'latency_test' in all_results:
            chart_path = self.generate_latency_chart(all_results['latency_test'])
            if chart_path:
                charts['latency_test'] = chart_path
                
        if 'availability_test' in all_results:
            chart_path = self.generate_availability_chart(all_results['availability_test'])
            if chart_path:
                charts['availability_test'] = chart_path
                
        if 'cost_analysis' in all_results:
            chart_path = self.generate_cost_chart(all_results['cost_analysis'])
            if chart_path:
                charts['cost_analysis'] = chart_path
                
        return charts