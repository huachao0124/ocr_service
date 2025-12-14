"""
Report Generator - 生成测试报告（Markdown、CSV、JSON格式）
"""

import json
import csv
import os
from datetime import datetime
from typing import Dict, List, Any


class ReportGenerator:
    """测试报告生成器"""
    
    def __init__(self, output_dir: str = "tests/results"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
    def generate_markdown_report(self, test_results: Dict[str, Any], filename: str = "test_report.md") -> str:
        """生成 Markdown 格式报告"""
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write("# OCR Service Performance Test Report\n\n")
            f.write(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write("---\n\n")
            
            # 概述
            f.write("## 1. Executive Summary\n\n")
            
            if 'load_test' in test_results:
                load = test_results['load_test']['summary']
                f.write("### Load Test Results\n\n")
                f.write(f"- **Total Requests:** {load['total_requests']}\n")
                f.write(f"- **Success Rate:** {load['success_rate']:.2f}%\n")
                f.write(f"- **Average Response Time:** {load['avg_response_time']:.2f} ms\n")
                f.write(f"- **P95 Response Time:** {load['p95_response_time']:.2f} ms\n")
                f.write(f"- **Throughput:** {load['requests_per_second']:.2f} req/s\n\n")
            
            if 'latency_test' in test_results:
                latency = test_results['latency_test']['summary']
                f.write("### Latency Test Results\n\n")
                f.write(f"- **Average Latency:** {latency['avg_response_time']:.2f} ms\n")
                f.write(f"- **P50 Latency:** {latency['median_response_time']:.2f} ms\n")
                f.write(f"- **P99 Latency:** {latency['p99_response_time']:.2f} ms\n\n")
            
            if 'availability_test' in test_results:
                avail = test_results['availability_test']['summary']
                f.write("### Availability Test Results\n\n")
                f.write(f"- **Uptime:** {avail.get('uptime_percentage', 0):.2f}%\n")
                f.write(f"- **Total Checks:** {avail.get('total_checks', 0)}\n")
                f.write(f"- **Failed Checks:** {avail.get('failed_checks', 0)}\n\n")
            
            # 详细结果
            f.write("---\n\n")
            f.write("## 2. Detailed Results\n\n")
            
            # Load Test 详细
            if 'load_test' in test_results:
                f.write("### 2.1 Load Test Details\n\n")
                f.write("| Phase | Requests | Success Rate | Avg Time | P95 Time | P99 Time |\n")
                f.write("|-------|----------|--------------|----------|----------|----------|\n")
                
                for phase, stats in test_results['load_test'].get('phase_summaries', {}).items():
                    f.write(f"| {phase} | {stats['total_requests']} | {stats['success_rate']:.1f}% | ")
                    f.write(f"{stats['avg_response_time']:.0f} ms | {stats['p95_response_time']:.0f} ms | ")
                    f.write(f"{stats['p99_response_time']:.0f} ms |\n")
                f.write("\n")
            
            # Latency Test 详细
            if 'latency_test' in test_results and 'breakdown' in test_results['latency_test']:
                f.write("### 2.2 Latency Breakdown\n\n")
                f.write("| Component | Time (ms) | Percentage |\n")
                f.write("|-----------|-----------|------------|\n")
                
                breakdown = test_results['latency_test']['breakdown']
                total = sum(breakdown.values())
                for component, time_ms in breakdown.items():
                    pct = (time_ms / total * 100) if total > 0 else 0
                    f.write(f"| {component} | {time_ms:.2f} | {pct:.1f}% |\n")
                f.write("\n")
            
            # Cost Analysis
            if 'cost_analysis' in test_results:
                f.write("### 2.3 Cost Analysis\n\n")
                cost = test_results['cost_analysis']
                f.write(f"- **Monthly Estimated Cost:** ¥{cost.get('monthly_total', 0):.2f}\n")
                f.write(f"- **Cost per Request:** ¥{cost.get('cost_per_request', 0):.6f}\n")
                f.write(f"- **Cost per 1000 Requests:** ¥{cost.get('cost_per_1000_requests', 0):.4f}\n\n")
            
            f.write("---\n\n")
            f.write("## 3. Test Configuration\n\n")
            f.write("```json\n")
            f.write(json.dumps(test_results.get('config', {}), indent=2))
            f.write("\n```\n")
            
        print(f"[Report] Markdown report saved to: {filepath}")
        return filepath
    
    def generate_csv_summary(self, test_results: Dict[str, Any], filename: str = "test_summary.csv") -> str:
        """生成 CSV 格式摘要"""
        filepath = os.path.join(self.output_dir, filename)
        
        rows = []
        
        # Load Test
        if 'load_test' in test_results:
            summary = test_results['load_test']['summary']
            rows.append({
                'Test Type': 'Load Test',
                'Metric': 'Total Requests',
                'Value': summary['total_requests'],
                'Unit': 'count'
            })
            rows.append({
                'Test Type': 'Load Test',
                'Metric': 'Success Rate',
                'Value': f"{summary['success_rate']:.2f}",
                'Unit': '%'
            })
            rows.append({
                'Test Type': 'Load Test',
                'Metric': 'Avg Response Time',
                'Value': f"{summary['avg_response_time']:.2f}",
                'Unit': 'ms'
            })
            rows.append({
                'Test Type': 'Load Test',
                'Metric': 'P95 Response Time',
                'Value': f"{summary['p95_response_time']:.2f}",
                'Unit': 'ms'
            })
            rows.append({
                'Test Type': 'Load Test',
                'Metric': 'P99 Response Time',
                'Value': f"{summary['p99_response_time']:.2f}",
                'Unit': 'ms'
            })
            rows.append({
                'Test Type': 'Load Test',
                'Metric': 'Throughput',
                'Value': f"{summary['requests_per_second']:.2f}",
                'Unit': 'req/s'
            })
        
        # Latency Test
        if 'latency_test' in test_results:
            summary = test_results['latency_test']['summary']
            rows.append({
                'Test Type': 'Latency Test',
                'Metric': 'Avg Latency',
                'Value': f"{summary['avg_response_time']:.2f}",
                'Unit': 'ms'
            })
            rows.append({
                'Test Type': 'Latency Test',
                'Metric': 'P50 Latency',
                'Value': f"{summary['median_response_time']:.2f}",
                'Unit': 'ms'
            })
            rows.append({
                'Test Type': 'Latency Test',
                'Metric': 'P99 Latency',
                'Value': f"{summary['p99_response_time']:.2f}",
                'Unit': 'ms'
            })
        
        # Availability Test
        if 'availability_test' in test_results:
            summary = test_results['availability_test']['summary']
            rows.append({
                'Test Type': 'Availability Test',
                'Metric': 'Uptime',
                'Value': f"{summary.get('uptime_percentage', 0):.2f}",
                'Unit': '%'
            })
        
        # Write CSV
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            if rows:
                writer = csv.DictWriter(f, fieldnames=['Test Type', 'Metric', 'Value', 'Unit'])
                writer.writeheader()
                writer.writerows(rows)
                
        print(f"[Report] CSV summary saved to: {filepath}")
        return filepath
    
    def generate_json_report(self, test_results: Dict[str, Any], filename: str = "test_results.json") -> str:
        """生成 JSON 格式完整报告"""
        filepath = os.path.join(self.output_dir, filename)
        
        report = {
            "generated_at": datetime.now().isoformat(),
            "results": test_results
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
            
        print(f"[Report] JSON report saved to: {filepath}")
        return filepath