"""
Cost Analysis - 成本分析脚本
计算云服务使用成本
"""

import json
import os
import sys
from datetime import datetime
from typing import Dict, Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class CostAnalyzer:
    """成本分析器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.cost_config = config.get('cost', {})
        
        # 默认腾讯云价格（人民币）
        self.prices = {
            'cvm_hourly_rate': self.cost_config.get('cvm_hourly_rate', 1.67),  # S5.2XLARGE16
            'gpu_hourly_rate': self.cost_config.get('gpu_hourly_rate', 5.90),  # GN7
            'bandwidth_per_gb': self.cost_config.get('bandwidth_per_gb', 0.80),
            'storage_per_gb_month': self.cost_config.get('storage_per_gb_month', 0.50),
            'cos_storage_per_gb': self.cost_config.get('cos_storage_per_gb', 0.118),
            'cos_request_per_10k': self.cost_config.get('cos_request_per_10k', 0.01),
            'clb_hourly_rate': self.cost_config.get('clb_hourly_rate', 0.02),
            'monitor_per_metric': self.cost_config.get('monitor_per_metric', 0.30),
        }
        
    def calculate_monthly_cost(
        self,
        hours_per_month: int = 720,  # 24 * 30
        use_gpu: bool = False,
        bandwidth_gb: float = 100,
        storage_gb: float = 150,
        cos_storage_gb: float = 10,
        monthly_requests: int = 100000,
        custom_metrics: int = 10
    ) -> Dict[str, Any]:
        """计算月度成本"""
        
        # 计算各项成本
        compute_cost = (
            self.prices['gpu_hourly_rate'] if use_gpu 
            else self.prices['cvm_hourly_rate']
        ) * hours_per_month
        
        bandwidth_cost = bandwidth_gb * self.prices['bandwidth_per_gb']
        storage_cost = storage_gb * self.prices['storage_per_gb_month']
        cos_cost = (
            cos_storage_gb * self.prices['cos_storage_per_gb'] +
            (monthly_requests / 10000) * self.prices['cos_request_per_10k']
        )
        lb_cost = self.prices['clb_hourly_rate'] * hours_per_month
        monitor_cost = custom_metrics * self.prices['monitor_per_metric']
        
        # 总成本
        total_cost = compute_cost + bandwidth_cost + storage_cost + cos_cost + lb_cost + monitor_cost
        
        # 每请求成本
        cost_per_request = total_cost / monthly_requests if monthly_requests > 0 else 0
        cost_per_1000 = cost_per_request * 1000
        
        return {
            'analysis_date': datetime.now().isoformat(),
            'parameters': {
                'hours_per_month': hours_per_month,
                'use_gpu': use_gpu,
                'bandwidth_gb': bandwidth_gb,
                'storage_gb': storage_gb,
                'cos_storage_gb': cos_storage_gb,
                'monthly_requests': monthly_requests
            },
            'breakdown': {
                'Compute (CVM/GPU)': round(compute_cost, 2),
                'Bandwidth': round(bandwidth_cost, 2),
                'Block Storage': round(storage_cost, 2),
                'Object Storage (COS)': round(cos_cost, 2),
                'Load Balancer (CLB)': round(lb_cost, 2),
                'Monitoring': round(monitor_cost, 2)
            },
            'monthly_total': round(total_cost, 2),
            'cost_per_request': round(cost_per_request, 6),
            'cost_per_1000_requests': round(cost_per_1000, 4),
            'currency': 'CNY',
            'instance_type': 'GPU (GN7)' if use_gpu else 'CPU (S5.2XLARGE16)'
        }
    
    def compare_configurations(self) -> Dict[str, Any]:
        """比较不同配置的成本"""
        configurations = [
            {
                'name': 'CPU Only (Low Traffic)',
                'params': {
                    'use_gpu': False,
                    'bandwidth_gb': 50,
                    'monthly_requests': 50000
                }
            },
            {
                'name': 'CPU Only (Medium Traffic)',
                'params': {
                    'use_gpu': False,
                    'bandwidth_gb': 100,
                    'monthly_requests': 100000
                }
            },
            {
                'name': 'GPU (Medium Traffic)',
                'params': {
                    'use_gpu': True,
                    'bandwidth_gb': 100,
                    'monthly_requests': 100000
                }
            },
            {
                'name': 'GPU (High Traffic)',
                'params': {
                    'use_gpu': True,
                    'bandwidth_gb': 500,
                    'monthly_requests': 500000
                }
            }
        ]
        
        comparisons = []
        for cfg in configurations:
            result = self.calculate_monthly_cost(**cfg['params'])
            result['configuration_name'] = cfg['name']
            comparisons.append(result)
        
        return {
            'comparison_date': datetime.now().isoformat(),
            'configurations': comparisons
        }
    
    def generate_report(self, use_gpu: bool = False, monthly_requests: int = 100000) -> Dict[str, Any]:
        """生成完整成本报告"""
        
        # 单配置分析
        single_analysis = self.calculate_monthly_cost(
            use_gpu=use_gpu,
            monthly_requests=monthly_requests
        )
        
        # 多配置比较
        comparison = self.compare_configurations()
        
        return {
            'report_generated': datetime.now().isoformat(),
            'primary_analysis': single_analysis,
            'configuration_comparison': comparison
        }
    
    def save_report(self, output_dir: str = "tests/results") -> str:
        """保存成本报告"""
        os.makedirs(output_dir, exist_ok=True)
        
        report = self.generate_report()
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"cost_analysis_{timestamp}.json"
        filepath = os.path.join(output_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"[CostAnalysis] Report saved to: {filepath}")
        return filepath


def main():
    """主函数"""
    config_path = "tests/config/test_config.json"
    
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            config = json.load(f)
    else:
        config = {}
    
    analyzer = CostAnalyzer(config)
    
    # 生成报告
    report = analyzer.generate_report(use_gpu=False, monthly_requests=100000)
    
    # 打印摘要
    print("\n" + "=" * 60)
    print("  COST ANALYSIS REPORT")
    print("=" * 60)
    
    primary = report['primary_analysis']
    print(f"\n  Configuration: {primary['instance_type']}")
    print(f"  Monthly Requests: {primary['parameters']['monthly_requests']:,}")
    print("\n  Cost Breakdown:")
    print("-" * 40)
    
    for item, cost in primary['breakdown'].items():
        print(f"    {item}: ¥{cost:.2f}")
    
    print("-" * 40)
    print(f"    TOTAL: ¥{primary['monthly_total']:.2f}/month")
    print(f"\n  Cost Efficiency:")
    print(f"    Per Request: ¥{primary['cost_per_request']:.6f}")
    print(f"    Per 1000 Requests: ¥{primary['cost_per_1000_requests']:.4f}")
    
    print("\n" + "=" * 60)
    print("  CONFIGURATION COMPARISON")
    print("=" * 60)
    print(f"\n  {'Configuration':<30} {'Monthly Cost':>15} {'Per 1000 Req':>15}")
    print("-" * 60)
    
    for cfg in report['configuration_comparison']['configurations']:
        print(f"  {cfg['configuration_name']:<30} ¥{cfg['monthly_total']:>13.2f} ¥{cfg['cost_per_1000_requests']:>13.4f}")
    
    print("=" * 60 + "\n")
    
    # 保存报告
    output_path = analyzer.save_report()
    print(f"Full report saved to: {output_path}")
    
    return report


if __name__ == "__main__":
    main()