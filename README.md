# 🔍 OCR Cloud Service

A deep learning-based OCR (Optical Character Recognition) service deployed on cloud infrastructure, supporting Chinese and English text detection and recognition.

## ✨ Features

- 📷 Multi-format support: JPEG, PNG, WebP, BMP
- 📝 Chinese & English recognition (10,795+ characters)
- 🎯 Returns bounding boxes and confidence scores
- 🐳 Docker deployment

## 🚀 Quick Start

### Docker Deployment (Recommended)

```bash
git clone https://github.com/huachao0124/ocr_service
cd ocr-service
docker-compose up -d --build

# Access http://localhost:8000
```

### Local Development

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 📖 API Usage

### OCR Recognition
```bash
curl -X POST "http://localhost:8000/api/ocr" \
  -F "file=@image.jpg"
```

## 📁 Project Structure

```
ocr_service/
├── app/
│   ├── main.py              # FastAPI application
│   └── ocr_engine.py        # OCR inference engine
├── models/onnxs/            # ONNX model files
├── utils/                   # Character dictionary
├── static/index.html        # Web interface
├── tests/                   # Performance tests
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```



## ☁️ Cloud Deployment

```bash
# Tencent Cloud CVM
ssh your-user-name@your-server-ip
# for example: for me it is: ssh ubuntu@124.220.159.243
git clone https://github.com/huachao0124/ocr_service
cd ocr-service
docker-compose up -d --build
```

## ☁️ Browser Test

I have run the service on my cloud server. You can visit it on http://124.220.159.243:8000/.
