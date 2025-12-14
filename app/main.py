from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import numpy as np
import cv2
from PIL import Image
import io
import base64
import json
from typing import Optional
import os

from .ocr_engine import OCREngine

app = FastAPI(
    title="OCR Service API",
    description="文字识别服务",
    version="1.0.0"
)

# CORS 设置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局 OCR 引擎实例
ocr_engine: Optional[OCREngine] = None

@app.on_event("startup")
async def startup_event():
    """应用启动时加载模型"""
    global ocr_engine
    print("正在加载 OCR 模型...")
    ocr_engine = OCREngine(
        model_det_path='models/onnxs/ocrv2det16epuint8.onnx',
        model_cls_path='models/onnxs/repsvtr_tiny_d4_reparameterized_with_preprocess.onnx',
        model_rec_path='models/onnxs/ocrv2recfinalv4.onnx',
        char_dict_path='utils/charset_zh10795_ezrizhang.txt',
        use_gpu=False
    )
    print("OCR 模型加载完成！")

@app.get("/", response_class=HTMLResponse)
async def root():
    """返回前端页面"""
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {"status": "healthy", "model_loaded": ocr_engine is not None}

@app.post("/api/ocr")
async def ocr_recognize(file: UploadFile = File(...)):
    """
    OCR 识别接口
    
    - **file**: 上传的图片文件
    
    返回识别结果
    """
    if ocr_engine is None:
        raise HTTPException(status_code=503, detail="OCR 引擎未就绪")
    
    # 检查文件类型
    allowed_types = ["image/jpeg", "image/png", "image/webp", "image/bmp", "image/gif"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {file.content_type}")
    
    try:
        # 读取图片
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            raise HTTPException(status_code=400, detail="无法解析图片")
        
        # 执行 OCR
        result = ocr_engine.recognize(img)
        
        return JSONResponse(content={
            "success": True,
            "data": result
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR 处理失败: {str(e)}")

@app.post("/api/ocr/base64")
async def ocr_recognize_base64(data: dict):
    """
    OCR 识别接口（Base64 输入）
    
    - **image**: Base64 编码的图片
    """
    if ocr_engine is None:
        raise HTTPException(status_code=503, detail="OCR 引擎未就绪")
    
    try:
        image_data = data.get("image", "")
        # 移除 data URL 前缀
        if "," in image_data:
            image_data = image_data.split(",")[1]
        
        # 解码 Base64
        img_bytes = base64.b64decode(image_data)
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            raise HTTPException(status_code=400, detail="无法解析图片")
        
        # 执行 OCR
        result = ocr_engine.recognize(img)
        
        return JSONResponse(content={
            "success": True,
            "data": result
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR 处理失败: {str(e)}")

# 挂载静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)