"""
Load Test - 负载测试脚本
测试系统在不同并发负载下的性能表现
"""

import asyncio
import aiohttp
import time
import json
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional, Any

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tests.utils.metrics_collector import MetricsCollector, RequestResult


class LoadTester:
    """负载测试器"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.base_url = config['service']['base_url']
        self.ocr_endpoint = config['service']['ocr_endpoint']
        self.test_images = config['test_images']
        self.load_config = config['load_test']
        self.timeout = self.load_config.get('timeout', 30)
        
        self.metrics = MetricsCollector("Load Test", "load_test")
        self.current_phase = ""
        
    def _get_test_image(self) -> str:
        """获取测试图片路径"""
        # 按优先级选择存在的测试图片
        for key, path in self.test_images.items():
            if os.path.exists(path):
                return path
        
        # 如果没有测试图片，创建一个简单的测试图片
        test_image_path = "tests/images/test_generated.jpg"
        os.makedirs(os.path.dirname(test_image_path), exist_ok=True)
        
        if not os.path.exists(test_image_path):
            try:
                from PIL import Image, ImageDraw, ImageFont
                img = Image.new('RGB', (400, 100), color='white')
                draw = ImageDraw.Draw(img)
                draw.text((50, 30), "Hello OCR Test 你好世界", fill='black')
                img.save(test_image_path, 'JPEG')
                print(f"[LoadTest] Generated test image: {test_image_path}")
            except ImportError:
                # 如果没有 PIL，创建一个最小的 JPEG
                # 这是一个 1x1 红色像素的最小 JPEG
                minimal_jpeg = bytes([
                    0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00, 0x01,
                    0x01, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0xFF, 0xDB, 0x00, 0x43,
                    0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08, 0x07, 0x07, 0x07, 0x09,
                    0x09, 0x08, 0x0A, 0x0C, 0x14, 0x0D, 0x0C, 0x0B, 0x0B, 0x0C, 0x19, 0x12,
                    0x13, 0x0F, 0x14, 0x1D, 0x1A, 0x1F, 0x1E, 0x1D, 0x1A, 0x1C, 0x1C, 0x20,
                    0x24, 0x2E, 0x27, 0x20, 0x22, 0x2C, 0x23, 0x1C, 0x1C, 0x28, 0x37, 0x29,
                    0x2C, 0x30, 0x31, 0x34, 0x34, 0x34, 0x1F, 0x27, 0x39, 0x3D, 0x38, 0x32,
                    0x3C, 0x2E, 0x33, 0x34, 0x32, 0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01,
                    0x00, 0x01, 0x01, 0x01, 0x11, 0x00, 0xFF, 0xC4, 0x00, 0x1F, 0x00, 0x00,
                    0x01, 0x05, 0x01, 0x01, 0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00,
                    0x00, 0x00, 0x00, 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
                    0x09, 0x0A, 0x0B, 0xFF, 0xC4, 0x00, 0xB5, 0x10, 0x00, 0x02, 0x01, 0x03,
                    0x03, 0x02, 0x04, 0x03, 0x05, 0x05, 0x04, 0x04, 0x00, 0x00, 0x01, 0x7D,
                    0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06,
                    0x13, 0x51, 0x61, 0x07, 0x22, 0x71, 0x14, 0x32, 0x81, 0x91, 0xA1, 0x08,
                    0xFF, 0xDA, 0x00, 0x08, 0x01, 0x01, 0x00, 0x00, 0x3F, 0x00, 0xFB, 0xD5,
                    0xDB, 0x20, 0xB8, 0xFF, 0xD9
                ])
                with open(test_image_path, 'wb') as f:
                    f.write(minimal_jpeg)
                print(f"[LoadTest] Generated minimal test image: {test_image_path}")
        
        return test_image_path
    
    async def send_request(self, session: aiohttp.ClientSession, image_path: str) -> RequestResult:
        """发送单个 OCR 请求"""
        start_time = time.time()
        url = f"{self.base_url}{self.ocr_endpoint}"
        
        try:
            with open(image_path, 'rb') as f:
                data = aiohttp.FormData()
                data.add_field('file', f, filename='test.jpg', content_type='image/jpeg')
                
                async with session.post(
                    url,
                    data=data,
                    timeout=aiohttp.ClientTimeout(total=self.timeout)
                ) as response:
                    response_body = await response.text()
                    response_time = (time.time() - start_time) * 1000
                    
                    return RequestResult(
                        timestamp=datetime.now().isoformat(),
                        response_time_ms=response_time,
                        status_code=response.status,
                        success=200 <= response.status < 400,
                        content_length=len(response_body),
                        phase=self.current_phase
                    )
                    
        except asyncio.TimeoutError:
            return RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=(time.time() - start_time) * 1000,
                status_code=0,
                success=False,
                error_message="Request timeout",
                phase=self.current_phase
            )
        except Exception as e:
            return RequestResult(
                timestamp=datetime.now().isoformat(),
                response_time_ms=(time.time() - start_time) * 1000,
                status_code=0,
                success=False,
                error_message=str(e),
                phase=self.current_phase
            )
    
    async def run_phase(self, session: aiohttp.ClientSession, phase: Dict[str, Any], image_path: str):
        """运行单个测试阶段"""
        phase_name = phase['name']
        duration = phase['duration']
        
        self.current_phase = phase_name
        print(f"\n[LoadTest] Starting phase: {phase_name} (duration: {duration}s)")
        
        start_time = time.time()
        request_count = 0
        
        while time.time() - start_time < duration:
            # 计算当前 RPS
            if 'rps_start' in phase and 'rps_end' in phase:
                # 线性增长
                progress = (time.time() - start_time) / duration
                current_rps = phase['rps_start'] + (phase['rps_end'] - phase['rps_start']) * progress
            else:
                current_rps = phase.get('rps', 1)
            
            # 发送请求
            result = await self.send_request(session, image_path)
            self.metrics.add_result(result)
            request_count += 1
            
            # 控制请求速率
            interval = 1.0 / max(current_rps, 0.1)
            await asyncio.sleep(interval)
            
            # 进度显示
            elapsed = time.time() - start_time
            if request_count % 10 == 0:
                print(f"  [{phase_name}] {elapsed:.0f}s / {duration}s - {request_count} requests sent")
        
        print(f"[LoadTest] Phase {phase_name} completed: {request_count} requests")
    
    async def run_all_phases(self):
        """运行所有测试阶段"""
        print("\n" + "=" * 60)
        print("  LOAD TEST STARTING")
        print("=" * 60)
        
        self.metrics.start()
        
        image_path = self._get_test_image()
        print(f"[LoadTest] Using test image: {image_path}")
        
        connector = aiohttp.TCPConnector(
            limit=self.load_config.get('max_concurrent', 50),
            force_close=False
        )
        
        async with aiohttp.ClientSession(connector=connector) as session:
            # 先做健康检查
            try:
                async with session.get(f"{self.base_url}/health", timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status != 200:
                        print(f"[LoadTest] Warning: Health check returned status {resp.status}")
                    else:
                        print(f"[LoadTest] Health check passed")
            except Exception as e:
                print(f"[LoadTest] Warning: Health check failed: {e}")
            
            # 运行各阶段
            for phase in self.load_config['phases']:
                await self.run_phase(session, phase, image_path)
        
        self.metrics.stop()
        self.metrics.print_summary()
        
        return self.metrics.to_dict()
    
    def run(self) -> Dict[str, Any]:
        """同步运行接口"""
        return asyncio.run(self.run_all_phases())
    
    def save_results(self, output_dir: str = "tests/results") -> str:
        """保存测试结果"""
        return self.metrics.save(output_dir)


def main():
    """主函数"""
    # 加载配置
    config_path = "tests/config/test_config.json"
    
    if not os.path.exists(config_path):
        print(f"Error: Config file not found: {config_path}")
        print("Creating default config...")
        os.makedirs(os.path.dirname(config_path), exist_ok=True)
        default_config = {
            "service": {
                "base_url": "http://localhost:8000",
                "health_endpoint": "/health",
                "ocr_endpoint": "/api/ocr"
            },
            "test_images": {
                "document": "tests/images/document.png",
                "scene_text": "tests/images/scene_text.jpg"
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
            }
        }
        with open(config_path, 'w') as f:
            json.dump(default_config, f, indent=2)
        config = default_config
    else:
        with open(config_path, 'r') as f:
            config = json.load(f)
    
    # 运行测试
    tester = LoadTester(config)
    results = tester.run()
    
    # 保存结果
    output_path = tester.save_results()
    print(f"\nResults saved to: {output_path}")
    
    return results


if __name__ == "__main__":
    main()