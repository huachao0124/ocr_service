FROM python:3.9-bullseye

RUN ln -snf /usr/share/zoneinfo/Asia/Shanghai /etc/localtime && echo Asia/Shanghai > /etc/timezone

RUN echo "deb https://mirrors.tencent.com/debian/ bullseye main non-free contrib" > /etc/apt/sources.list && \
    echo "deb https://mirrors.tencent.com/debian/ bullseye-updates main non-free contrib" >> /etc/apt/sources.list && \
    echo "deb https://mirrors.tencent.com/debian-security bullseye-security main" >> /etc/apt/sources.list
RUN sed -i \
    -e 's|http://deb.debian.org|http://mirrors.tencent.com|g' \
    -e 's|http://security.debian.org|http://mirrors.tencent.com|g' \
    /etc/apt/sources.list

RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    fonts-wqy-microhei \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip3 install --no-cache-dir -r requirements.txt -i https://mirrors.tencent.com/pypi/simple/

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]