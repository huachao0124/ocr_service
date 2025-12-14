"""
Metrics Collector - 统一的测试数据收集和统计工具
"""

import json
import os
import statistics
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional


@dataclass
class RequestResult:
    """单次请求的结果"""
    timestamp: str
    response_time_ms: float
    status_code: int
    success: bool
    content_length: int = 0
    error_message: str = ""
    phase: str = ""
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TestSummary:
    """测试统计摘要"""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    success_rate: float = 0.0
    
    min_response_time: float = 0.0
    max_response_time: float = 0.0
    avg_response_time: float = 0.0
    median_response_time: float = 0.0
    p95_response_time: float = 0.0
    p99_response_time: float = 0.0
    std_dev_response_time: float = 0.0
    
    total_bytes_transferred: int = 0
    requests_per_second: float = 0.0
    
    def to_dict(self) -> dict:
        return asdict(self)


class MetricsCollector:
    """测试指标收集器"""
    
    def __init__(self, test_name: str, test_type: str):
        self.test_name = test_name
        self.test_type = test_type
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.results: List[RequestResult] = []
        self.metadata: Dict[str, Any] = {}
        self.phase_results: Dict[str, List[RequestResult]] = {}
        
    def start(self):
        """开始测试"""
        self.start_time = datetime.now()
        print(f"[{self.test_type}] Test started at {self.start_time.isoformat()}")
        
    def stop(self):
        """结束测试"""
        self.end_time = datetime.now()
        duration = (self.end_time - self.start_time).total_seconds()
        print(f"[{self.test_type}] Test completed at {self.end_time.isoformat()}")
        print(f"[{self.test_type}] Total duration: {duration:.2f} seconds")
        
    def add_result(self, result: RequestResult):
        """添加单次请求结果"""
        self.results.append(result)
        
        # 按阶段分组
        if result.phase:
            if result.phase not in self.phase_results:
                self.phase_results[result.phase] = []
            self.phase_results[result.phase].append(result)
            
    def add_metadata(self, key: str, value: Any):
        """添加元数据"""
        self.metadata[key] = value
        
    def calculate_percentile(self, sorted_values: List[float], percentile: float) -> float:
        """计算百分位数"""
        if not sorted_values:
            return 0.0
        index = int(len(sorted_values) * percentile)
        index = min(index, len(sorted_values) - 1)
        return sorted_values[index]
    
    def calculate_summary(self, results: Optional[List[RequestResult]] = None) -> TestSummary:
        """计算统计摘要"""
        if results is None:
            results = self.results
            
        if not results:
            return TestSummary()
            
        summary = TestSummary()
        summary.total_requests = len(results)
        summary.successful_requests = sum(1 for r in results if r.success)
        summary.failed_requests = summary.total_requests - summary.successful_requests
        summary.success_rate = (summary.successful_requests / summary.total_requests * 100) if summary.total_requests > 0 else 0
        
        # 响应时间统计（只统计成功的请求）
        response_times = sorted([r.response_time_ms for r in results if r.success])
        
        if response_times:
            summary.min_response_time = min(response_times)
            summary.max_response_time = max(response_times)
            summary.avg_response_time = statistics.mean(response_times)
            summary.median_response_time = statistics.median(response_times)
            summary.p95_response_time = self.calculate_percentile(response_times, 0.95)
            summary.p99_response_time = self.calculate_percentile(response_times, 0.99)
            
            if len(response_times) > 1:
                summary.std_dev_response_time = statistics.stdev(response_times)
        
        # 数据传输统计
        summary.total_bytes_transferred = sum(r.content_length for r in results)
        
        # 计算 RPS
        if self.start_time and self.end_time:
            duration = (self.end_time - self.start_time).total_seconds()
            if duration > 0:
                summary.requests_per_second = summary.total_requests / duration
                
        return summary
    
    def get_phase_summaries(self) -> Dict[str, TestSummary]:
        """获取各阶段的统计摘要"""
        return {
            phase: self.calculate_summary(results)
            for phase, results in self.phase_results.items()
        }
    
    def to_dict(self) -> dict:
        """转换为字典格式"""
        summary = self.calculate_summary()
        phase_summaries = self.get_phase_summaries()
        
        return {
            "test_name": self.test_name,
            "test_type": self.test_type,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": (self.end_time - self.start_time).total_seconds() if self.start_time and self.end_time else 0,
            "metadata": self.metadata,
            "summary": summary.to_dict(),
            "phase_summaries": {phase: s.to_dict() for phase, s in phase_summaries.items()},
            "results": [r.to_dict() for r in self.results]
        }
    
    def save(self, output_dir: str) -> str:
        """保存测试结果到文件"""
        os.makedirs(output_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.test_type}_{timestamp}.json"
        filepath = os.path.join(output_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)
            
        print(f"[{self.test_type}] Results saved to: {filepath}")
        return filepath
    
    def print_summary(self):
        """打印测试摘要"""
        summary = self.calculate_summary()
        
        print("\n" + "=" * 60)
        print(f"  {self.test_name} - Test Summary")
        print("=" * 60)
        print(f"  Total Requests:     {summary.total_requests}")
        print(f"  Successful:         {summary.successful_requests}")
        print(f"  Failed:             {summary.failed_requests}")
        print(f"  Success Rate:       {summary.success_rate:.2f}%")
        print("-" * 60)
        print(f"  Min Response Time:  {summary.min_response_time:.2f} ms")
        print(f"  Avg Response Time:  {summary.avg_response_time:.2f} ms")
        print(f"  Median (P50):       {summary.median_response_time:.2f} ms")
        print(f"  P95 Response Time:  {summary.p95_response_time:.2f} ms")
        print(f"  P99 Response Time:  {summary.p99_response_time:.2f} ms")
        print(f"  Max Response Time:  {summary.max_response_time:.2f} ms")
        print("-" * 60)
        print(f"  Throughput:         {summary.requests_per_second:.2f} req/s")
        print(f"  Data Transferred:   {summary.total_bytes_transferred / 1024:.2f} KB")
        print("=" * 60 + "\n")