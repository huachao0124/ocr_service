"""
Run All Tests - 运行所有性能测试并生成报告
"""

import os
import sys
import json
import argparse
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.performance.load_test import LoadTester
from tests.performance.latency_test import LatencyTester
from tests.performance.availability_test import AvailabilityTester
from tests.performance.cost_analysis import CostAnalyzer
from tests.utils.report_generator import ReportGenerator
from tests.utils.chart_generator import ChartGenerator


def load_config(config_path: str = "tests/config/test_config.json") -> dict:
    """加载配置文件"""
    if os.path.exists(config_path):
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    else:
        print(f"Config file not found: {config_path}")
        print("Using default configuration...")
        return get_default_config()


def get_default_config() -> dict:
    """获取默认配置"""
    return {
        "service": {
            "base_url": "http://localhost:8000",
            "health_endpoint": "/health",
            "ocr_endpoint": "/api/ocr"
        },
        "test_images": {
            "document": "tests/images/document.jpg",
            "scene_text": "tests/images/scene_text.jpg",
            "handwritten": "tests/images/handwritten.jpg"
        },
        "load_test": {
            "phases": [
                {"name": "warmup", "duration": 30, "rps": 1},
                {"name": "ramp_up", "duration": 60, "rps_start": 1, "rps_end": 5},
                {"name": "sustained", "duration": 60, "rps": 5},
                {"name": "spike", "duration": 30, "rps": 10}
            ],
            "timeout": 30,
            "max_concurrent": 20
        },
        "latency_test": {
            "iterations": 50,
            "interval_ms": 1000,
            "timeout": 30,
            "warmup_requests": 3
        },
        "availability_test": {
            "check_interval_seconds": 30,
            "duration_hours": 0.1,
            "timeout": 10,
            "sla_target": 99.9
        },
        "cost": {
            "currency": "CNY",
            "cvm_hourly_rate": 1.67,
            "gpu_hourly_rate": 5.90
        },
        "output": {
            "results_dir": "tests/results",
            "charts_dir": "tests/results/charts"
        }
    }


def run_load_test(config: dict) -> dict:
    """运行负载测试"""
    print("\n" + "=" * 70)
    print("  PHASE 1: LOAD TESTING")
    print("=" * 70)
    
    try:
        tester = LoadTester(config)
        results = tester.run()
        tester.save_results(config['output']['results_dir'])
        return results
    except Exception as e:
        print(f"Load test failed: {e}")
        return {"error": str(e)}


def run_latency_test(config: dict) -> dict:
    """运行延迟测试"""
    print("\n" + "=" * 70)
    print("  PHASE 2: LATENCY TESTING")
    print("=" * 70)
    
    try:
        tester = LatencyTester(config)
        results = tester.run()
        tester.save_results(config['output']['results_dir'])
        return results
    except Exception as e:
        print(f"Latency test failed: {e}")
        return {"error": str(e)}


def run_availability_test(config: dict, quick: bool = True) -> dict:
    """运行可用性测试"""
    print("\n" + "=" * 70)
    print("  PHASE 3: AVAILABILITY TESTING")
    print("=" * 70)
    
    try:
        tester = AvailabilityTester(config)
        # 快速测试只运行5分钟
        duration = 5/60 if quick else None
        results = tester.run(duration_override=duration)
        tester.save_results(config['output']['results_dir'])
        return results
    except Exception as e:
        print(f"Availability test failed: {e}")
        return {"error": str(e)}


def run_cost_analysis(config: dict) -> dict:
    """运行成本分析"""
    print("\n" + "=" * 70)
    print("  PHASE 4: COST ANALYSIS")
    print("=" * 70)
    
    try:
        analyzer = CostAnalyzer(config)
        results = analyzer.generate_report()
        analyzer.save_report(config['output']['results_dir'])
        return results['primary_analysis']
    except Exception as e:
        print(f"Cost analysis failed: {e}")
        return {"error": str(e)}


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='OCR Service Performance Testing Suite')
    parser.add_argument('--config', type=str, default='tests/config/test_config.json',
                        help='Path to config file')
    parser.add_argument('--test', type=str, choices=['all', 'load', 'latency', 'availability', 'cost'],
                        default='all', help='Which test to run')
    parser.add_argument('--quick', action='store_true', 
                        help='Run quick tests (shorter duration)')
    parser.add_argument('--no-charts', action='store_true',
                        help='Skip chart generation')
    
    args = parser.parse_args()
    
    # 加载配置
    config = load_config(args.config)
    
    # 确保输出目录存在
    os.makedirs(config['output']['results_dir'], exist_ok=True)
    os.makedirs(config['output']['charts_dir'], exist_ok=True)
    
    print("\n" + "#" * 70)
    print("#" + " " * 68 + "#")
    print("#" + "  OCR SERVICE PERFORMANCE TESTING SUITE".center(68) + "#")
    print("#" + f"  Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}".center(68) + "#")
    print("#" + " " * 68 + "#")
    print("#" * 70)
    
    all_results = {
        'test_date': datetime.now().isoformat(),
        'config': config
    }
    
    # 运行测试
    if args.test in ['all', 'load']:
        all_results['load_test'] = run_load_test(config)
    
    if args.test in ['all', 'latency']:
        all_results['latency_test'] = run_latency_test(config)
    
    if args.test in ['all', 'availability']:
        all_results['availability_test'] = run_availability_test(config, quick=args.quick)
    
    if args.test in ['all', 'cost']:
        all_results['cost_analysis'] = run_cost_analysis(config)
    
    # 生成图表
    if not args.no_charts:
        print("\n" + "=" * 70)
        print("  GENERATING CHARTS")
        print("=" * 70)
        
        try:
            chart_gen = ChartGenerator(config['output']['charts_dir'])
            charts = chart_gen.generate_all_charts(all_results)
            all_results['charts'] = charts
            print(f"Generated {len(charts)} charts")
        except Exception as e:
            print(f"Chart generation failed: {e}")
    
    # 生成报告
    print("\n" + "=" * 70)
    print("  GENERATING REPORTS")
    print("=" * 70)
    
    try:
        report_gen = ReportGenerator(config['output']['results_dir'])
        report_gen.generate_markdown_report(all_results)
        report_gen.generate_csv_summary(all_results)
        report_gen.generate_json_report(all_results)
    except Exception as e:
        print(f"Report generation failed: {e}")
    
    # 最终摘要
    print("\n" + "#" * 70)
    print("#" + " " * 68 + "#")
    print("#" + "  TEST SUITE COMPLETED".center(68) + "#")
    print("#" + f"  Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}".center(68) + "#")
    print("#" + " " * 68 + "#")
    print("#" * 70)
    
    print(f"\nResults saved to: {config['output']['results_dir']}")
    print(f"Charts saved to: {config['output']['charts_dir']}")
    
    return all_results


if __name__ == "__main__":
    main()