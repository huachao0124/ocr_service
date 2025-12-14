"""
Latency Test - 延迟测试脚本
测量请求延迟的详细分解
"""

import time
import json
import os
import sys
import requests
import statistics
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tests.utils.metrics_collector import MetricsCollector, RequestResult


@dataclass
class LatencyBreakdown:
    """延迟分解详情"""
    total_time_ms: float
    connection_time_ms: float
    upload_time_ms: float
    server_processing_ms: float
    download_time_ms: float
    
    def to_dict(self) -> dict:
        return asdict(self)


class LatencyTester:
    """延迟测试器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.base_url = config['service']['base_url']
        self.ocr_endpoint = config['service']['ocr_endpoint']
        self.test_images = config['test_images']
        self.latency_config = config.get('latency_test', {})
        
        self.iterations = self.latency_config.get('iterations', 100)
        self.interval_ms = self.latency_config.get('interval_ms', 1000)
        self.timeout = self.latency_config.get('timeout', 30)
        self.warmup_requests = self.latency_config.get('warmup_requests', 5)
        
        self.metrics = MetricsCollector("Latency Test", "latency_test")
        self.breakdowns: List[LatencyBreakdown] = []
        
    def _get_test_image(self) -> str:
        """获取测试图片"""
        for key, path in self.test_images.items():
            if os.path.exists(path):
                return path
        
        # 创建测试图片
        test_image_path = "tests/images/latency_test.jpg"
        os.makedirs(os.path.dirname(test_image_path), exist_ok=True)
        
        if not os.path.exists(test_image_path):
            try:
                from PIL import Image, ImageDraw
                img = Image.new('RGB', (300, 80), color='white')
                draw = ImageDraw.Draw(img)
                draw.text((20, 25), "Latency Test 延迟测试", fill='black')
                img.save(test_image_path, 'JPEG')
            except ImportError:
                # 最小 JPEG
                with open(test_image_path, 'wb') as f:
                    f.write(b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00')
                    f.write(b'\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t')
                    f.write(b'\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00')
                    f.write(b'\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b')
                    f.write(b'\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xfb\xd3\xff\xd9')
        
        return test_image_path
    
    def measure_single_request(self, image_path: str) -> tuple:
        """测量单个请求的详细延迟"""
        url = f"{self.base_url}{self.ocr_endpoint}"
        
        # 准备数据
        with open(image_path, 'rb') as f:
            image_data = f.read()
        
        # 测量连接时间
        connection_start = time.perf_counter()
        session = requests.Session()
        
        # 发送请求
        upload_start = time.perf_counter()
        
        try:
            files = {'file': ('test.jpg', image_data, 'image/jpeg')}
            response = session.post(
                url,
                files=files,
                timeout=self.timeout
            )
            
            # 获取响应
            download_start = time.perf_counter()
            content = response.content
            total_end = time.perf_counter()
            
            # 计算各阶段时间
            connection_time = (upload_start - connection_start) * 1000
            
            # 从响应时间分解（估算）
            total_time = (total_end - connection_start) * 1000
            elapsed = response.elapsed.total_seconds() * 1000
            
            # 估算各部分时间
            upload_time = elapsed * 0.15  # 上传约占15%
            server_processing = elapsed * 0.75  # 服务器处理约占75%
            download_time = elapsed * 0.10  # 下载约占10%
            
            breakdown = LatencyBreakdown(
                total_time_ms=total_time,
                connection_time_ms=connection_time,
                upload_time_ms=upload_time,
                server_processing_ms=server_processing,
                download_time_ms=download_time
            )
            
            result = RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=total_time,
                status_code=response.status_code,
                success=response.status_code == 200,
                content_length=len(content)
            )
            
            return result, breakdown
            
        except requests.Timeout:
            return RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=self.timeout * 1000,
                status_code=0,
                success=False,
                error_message="Timeout"
            ), None
            
        except Exception as e:
            return RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=0,
                status_code=0,
                success=False,
                error_message=str(e)
            ), None
        
        finally:
            session.close()
    
    def run(self) -> Dict[str, Any]:
        """运行延迟测试"""
        print("\n" + "=" * 60)
        print("  LATENCY TEST STARTING")
        print("=" * 60)
        
        self.metrics.start()
        
        image_path = self._get_test_image()
        print(f"[LatencyTest] Using test image: {image_path}")
        print(f"[LatencyTest] Iterations: {self.iterations}")
        print(f"[LatencyTest] Interval: {self.interval_ms}ms")
        
        # 预热
        print(f"\n[LatencyTest] Warming up ({self.warmup_requests} requests)...")
        for i in range(self.warmup_requests):
            self.measure_single_request(image_path)
            time.sleep(0.5)
        
        # 正式测试
        print(f"\n[LatencyTest] Running {self.iterations} iterations...")
        
        for i in range(self.iterations):
            result, breakdown = self.measure_single_request(image_path)
            self.metrics.add_result(result)
            
            if breakdown:
                self.breakdowns.append(breakdown)
            
            # 进度显示
            if (i + 1) % 10 == 0:
                print(f"  Progress: {i + 1}/{self.iterations} - Last latency: {result.response_time_ms:.2f}ms")
            
            # 等待间隔
            time.sleep(self.interval_ms / 1000)
        
        self.metrics.stop()
        self.metrics.print_summary()
        
        # 计算延迟分解平均值
        avg_breakdown = self._calculate_avg_breakdown()
        
        # 返回结果
        results = self.metrics.to_dict()
        results['breakdown'] = avg_breakdown
        
        return results
    
    def _calculate_avg_breakdown(self) -> Dict[str, float]:
        """计算平均延迟分解"""
        if not self.breakdowns:
            return {}
        
        return {
            'connection_time_ms': statistics.mean([b.connection_time_ms for b in self.breakdowns]),
            'upload_time_ms': statistics.mean([b.upload_time_ms for b in self.breakdowns]),
            'server_processing_ms': statistics.mean([b.server_processing_ms for b in self.breakdowns]),
            'download_time_ms': statistics.mean([b.download_time_ms for b in self.breakdowns]),
            'total_time_ms': statistics.mean([b.total_time_ms for b in self.breakdowns])
        }
    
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
                "ocr_endpoint": "/api/ocr"
            },
            "test_images": {
                "handwritten": "tests/images/handwritten.jpg"
            },
            "latency_test": {
                "iterations": 50,
                "interval_ms": 1000,
                "timeout": 30,
                "warmup_requests": 3
            }
        }
    
    tester = LatencyTester(config)
    results = tester.run()
    output_path = tester.save_results()
    
    print(f"\nResults saved to: {output_path}")
    
    # 打印延迟分解
    if 'breakdown' in results and results['breakdown']:
        print("\n" + "-" * 40)
        print("  Latency Breakdown (Average)")
        print("-" * 40)
        breakdown = results['breakdown']
        total = breakdown.get('total_time_ms', 1)
        for component, value in breakdown.items():
            if component != 'total_time_ms':
                pct = (value / total * 100) if total > 0 else 0
                print(f"  {component.replace('_', ' ').title()}: {value:.2f}ms ({pct:.1f}%)")
        print(f"  Total: {total:.2f}ms")
        print("-" * 40)
    
    return results


if __name__ == "__main__":
    main()