#!/bin/bash
echo "============================================"
echo " Code Agent Setup"
echo "============================================"
echo

if [ ! -d ".venv" ]; then
    echo "[1/3] 가상환경 생성 중..."
    python3 -m venv .venv
else
    echo "[1/3] 가상환경 이미 존재"
fi

echo "[2/3] 패키지 설치 중..."
source .venv/bin/activate
pip install -r requirements.txt --quiet --trusted-host pypi.org --trusted-host files.pythonhosted.org

echo "[3/3] .env 확인 중..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo ".env.example → .env 복사 완료. 필요 시 수정하세요."
else
    echo ".env 이미 존재"
fi

echo
echo "============================================"
echo " 설치 완료! 실행 방법:"
echo "   source .venv/bin/activate"
echo "   python main.py [대상 디렉토리]"
echo "============================================"
