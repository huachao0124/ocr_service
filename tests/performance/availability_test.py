"""
Availability Test - 可用性测试脚本
持续监控服务可用性，记录宕机时间和恢复时间
"""

import time
import json
import os
import sys
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tests.utils.metrics_collector import MetricsCollector, RequestResult


@dataclass
class DowntimePeriod:
    """宕机时段"""
    start_time: str
    end_time: Optional[str]
    duration_seconds: float
    
    def to_dict(self) -> dict:
        return asdict(self)


class AvailabilityTester:
    """可用性测试器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.base_url = config['service']['base_url']
        self.health_endpoint = config['service'].get('health_endpoint', '/health')
        
        avail_config = config.get('availability_test', {})
        self.check_interval = avail_config.get('check_interval_seconds', 60)
        self.duration_hours = avail_config.get('duration_hours', 24)
        self.timeout = avail_config.get('timeout', 10)
        self.sla_target = avail_config.get('sla_target', 99.9)
        
        self.metrics = MetricsCollector("Availability Test", "availability_test")
        
        # 状态跟踪
        self.total_checks = 0
        self.successful_checks = 0
        self.failed_checks = 0
        self.downtime_periods: List[DowntimePeriod] = []
        self.current_downtime_start: Optional[datetime] = None
        self.is_service_up = True
        
    def perform_health_check(self) -> RequestResult:
        """执行健康检查"""
        url = f"{self.base_url}{self.health_endpoint}"
        start_time = time.time()
        
        try:
            response = requests.get(url, timeout=self.timeout)
            response_time = (time.time() - start_time) * 1000
            
            is_healthy = 200 <= response.status_code < 400
            
            return RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=response_time,
                status_code=response.status_code,
                success=is_healthy,
                content_length=len(response.content)
            )
            
        except requests.Timeout:
            return RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=self.timeout * 1000,
                status_code=0,
                success=False,
                error_message="Timeout"
            )
        except requests.ConnectionError:
            return RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=(time.time() - start_time) * 1000,
                status_code=0,
                success=False,
                error_message="Connection refused"
            )
        except Exception as e:
            return RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=(time.time() - start_time) * 1000,
                status_code=0,
                success=False,
                error_message=str(e)
            )
    
    def update_availability_status(self, result: RequestResult):
        """更新可用性状态"""
        self.total_checks += 1
        
        if result.success:
            self.successful_checks += 1
            
            # 检测服务恢复
            if not self.is_service_up and self.current_downtime_start:
                end_time = datetime.now()
                duration = (end_time - self.current_downtime_start).total_seconds()
                
                self.downtime_periods.append(DowntimePeriod(
                    start_time=self.current_downtime_start.isoformat(),
                    end_time=end_time.isoformat(),
                    duration_seconds=duration
                ))
                
                print(f"  [RECOVERY] Service recovered after {duration:.1f}s downtime")
                self.current_downtime_start = None
            
            self.is_service_up = True
            
        else:
            self.failed_checks += 1
            
            # 检测服务宕机
            if self.is_service_up:
                self.current_downtime_start = datetime.now()
                print(f"  [ALERT] Service DOWN at {self.current_downtime_start.isoformat()}")
            
            self.is_service_up = False
    
    def calculate_uptime(self) -> float:
        """计算可用性百分比"""
        if self.total_checks == 0:
            return 100.0
        return (self.successful_checks / self.total_checks) * 100
    
    def calculate_mttr(self) -> float:
        """计算平均恢复时间 (Mean Time To Recovery)"""
        if not self.downtime_periods:
            return 0.0
        total_downtime = sum(p.duration_seconds for p in self.downtime_periods)
        return total_downtime / len(self.downtime_periods)
    
    def run(self, duration_override: Optional[float] = None) -> Dict[str, Any]:
        """运行可用性测试"""
        print("\n" + "=" * 60)
        print("  AVAILABILITY TEST STARTING")
        print("=" * 60)
        
        duration_hours = duration_override if duration_override else self.duration_hours
        duration_seconds = duration_hours * 3600
        
        print(f"[AvailTest] Target URL: {self.base_url}{self.health_endpoint}")
        print(f"[AvailTest] Check interval: {self.check_interval}s")
        print(f"[AvailTest] Duration: {duration_hours} hours")
        print(f"[AvailTest] SLA Target: {self.sla_target}%")
        
        self.metrics.start()
        start_time = time.time()
        check_number = 0
        
        print(f"\n[AvailTest] Monitoring started at {datetime.now().isoformat()}")
        print("-" * 60)
        
        while time.time() - start_time < duration_seconds:
            check_number += 1
            result = self.perform_health_check()
            self.metrics.add_result(result)
            self.update_availability_status(result)
            
            # 状态显示
            uptime = self.calculate_uptime()
            status = "✓ UP" if result.success else "✗ DOWN"
            elapsed_hours = (time.time() - start_time) / 3600
            
            print(f"  Check #{check_number}: {status} | "
                  f"Response: {result.response_time_ms:.0f}ms | "
                  f"Uptime: {uptime:.2f}% | "
                  f"Elapsed: {elapsed_hours:.2f}h")
            
            # 等待下一次检查
            time.sleep(self.check_interval)
        
        # 处理测试结束时仍在宕机的情况
        if self.current_downtime_start:
            end_time = datetime.now()
            duration = (end_time - self.current_downtime_start).total_seconds()
            self.downtime_periods.append(DowntimePeriod(
                start_time=self.current_downtime_start.isoformat(),
                end_time=end_time.isoformat(),
                duration_seconds=duration
            ))
        
        self.metrics.stop()
        
        # 构建结果
        results = self.metrics.to_dict()
        results['summary'].update({
            'uptime_percentage': self.calculate_uptime(),
            'total_checks': self.total_checks,
            'successful_checks': self.successful_checks,
            'failed_checks': self.failed_checks,
            'mttr_seconds': self.calculate_mttr(),
            'total_downtime_seconds': sum(p.duration_seconds for p in self.downtime_periods),
            'incident_count': len(self.downtime_periods),
            'sla_target': self.sla_target,
            'sla_met': self.calculate_uptime() >= self.sla_target
        })
        results['downtime_periods'] = [p.to_dict() for p in self.downtime_periods]
        
        self._print_summary()
        
        return results
    
    def _print_summary(self):
        """打印可用性摘要"""
        uptime = self.calculate_uptime()
        mttr = self.calculate_mttr()
        total_downtime = sum(p.duration_seconds for p in self.downtime_periods)
        
        print("\n" + "=" * 60)
        print("  AVAILABILITY TEST SUMMARY")
        print("=" * 60)
        print(f"  Total Checks:      {self.total_checks}")
        print(f"  Successful:        {self.successful_checks}")
        print(f"  Failed:            {self.failed_checks}")
        print(f"  Uptime:            {uptime:.2f}%")
        print(f"  SLA Target:        {self.sla_target}%")
        print(f"  SLA Met:           {'✓ YES' if uptime >= self.sla_target else '✗ NO'}")
        print("-" * 60)
        print(f"  Incidents:         {len(self.downtime_periods)}")
        print(f"  Total Downtime:    {total_downtime:.1f}s ({total_downtime/60:.2f} min)")
        print(f"  MTTR:              {mttr:.1f}s")
        print("=" * 60 + "\n")
    
    def save_results(self, output_dir: str = "tests/results") -> str:
        """保存结果"""
        return self.metrics.save(output_dir)


def main():
    """主函数"""
    config_path = "tests/config/test_config.json"
    
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            config = json.load(f)
    else:
        config = {
            "service": {
                "base_url": "http://localhost:8000",
                "health_endpoint": "/health"
            },
            "availability_test": {
                "check_interval_seconds": 60,
                "duration_hours": 0.1,  # 6分钟用于快速测试
                "timeout": 10,
                "sla_target": 99.9
            }
        }
    
    # 快速测试：只运行 5 分钟
    quick_test_duration = 5 / 60  # 5分钟 = 0.083小时
    
    tester = AvailabilityTester(config)
    results = tester.run(duration_override=quick_test_duration)
    output_path = tester.save_results()
    
    print(f"\nResults saved to: {output_path}")
    
    return results


if __name__ == "__main__":
    main()