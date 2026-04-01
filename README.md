# BTC Trading Detector

비트코인 자동 매매 신호 감지 프로그램 (Phase 1 MVP)

업비트 API를 통해 KRW-BTC 시세를 수집하고, MA 크로스오버 / RSI 전략으로
매수/매도 신호를 감지하여 SQLite에 기록합니다.

## 기술 스택

| 항목 | 선택 | 이유 |
|------|------|------|
| 언어 | Python 3.12+ | 타입힌트 강화, 최신 생태계 |
| 패키지 관리 | uv | pip 대비 10~100× 빠른 설치 |
| HTTP 클라이언트 | httpx | async 지원, 타임아웃 내장 |
| 데이터 분석 | pandas + numpy | 캔들 처리, 지표 계산 |
| ORM | SQLAlchemy 2.x | 모델 정의 명확, 마이그레이션 용이 |
| DB (MVP) | SQLite | 설치 불필요, 로컬 개발 최적 |
| 설정 관리 | pydantic-settings | 타입 안전한 환경변수 파싱 |
| 재시도 | tenacity | 지수 백오프 재시도 |
| 테스트 | pytest | 표준 Python 테스트 프레임워크 |

## 폴더 구조

```
btcPackage/
  app/
    main.py                  # 진입점
    config.py                # 설정 (pydantic-settings)
    enums.py                 # 공통 열거형
    exchanges/
      base.py                # 거래소 추상 인터페이스
      upbit.py               # 업비트 어댑터 (Phase 1)
      binance.py             # 바이낸스 어댑터 (Phase 3)
    marketdata/
      fetcher.py             # 캔들 → DataFrame 변환
      websocket_client.py    # WebSocket 클라이언트 (Phase 2)
    strategies/
      base.py                # 전략 추상 인터페이스
      ma_cross.py            # MA 크로스오버 전략
      rsi.py                 # RSI 과매수/과매도 전략
      bollinger.py           # 볼린저 밴드 전략 (Phase 2)
    risk/
      manager.py             # 리스크 검증
    execution/
      order_service.py       # 모드별 주문 처리
      paper_wallet.py        # 모의투자 지갑
    storage/
      models.py              # SQLAlchemy ORM 모델
      sqlite.py              # DB 연결 관리
      repository.py          # 저장소 패턴
    notifier/
      logger_notifier.py     # 콘솔/파일 로그
      telegram_notifier.py   # Telegram 알림 (Phase 2)
    scheduler/
      loop.py                # 폴링 루프
    backtest/
      engine.py              # 백테스트 엔진 (Phase 2)
    utils/
      indicators.py          # 기술지표 계산
      retry.py               # 재시도 데코레이터
      time.py                # 시간 유틸리티
  tests/
    test_indicators.py
    test_strategies.py
    test_risk_manager.py
  .env.example
  pyproject.toml
  Dockerfile
  docker-compose.yml
```

## 빠른 시작

### 1. 환경 설정

```bash
# 저장소 클론 후
cp .env.example .env
# .env 파일 열어서 API 키 등 필요한 값 설정
```

### 2. 의존성 설치

```bash
# uv 사용 (권장)
pip install uv
uv pip install -e ".[dev]"

# 또는 pip 직접 사용
pip install -e ".[dev]"
```

### 3. 실행

```bash
# DETECT_ONLY 모드 (기본 — 주문 없음)
python -m app.main

# 또는 직접 실행
python app/main.py
```

### 4. Docker 실행

```bash
# .env 파일 준비 후
docker compose up -d

# 로그 확인
docker compose logs -f
```

## 환경변수 설명

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `APP_ENV` | `local` | 실행 환경 (local/staging/production) |
| `APP_MODE` | `DETECT_ONLY` | 실행 모드 (DETECT_ONLY/PAPER_TRADE/LIVE_TRADE) |
| `EXCHANGE` | `upbit` | 사용 거래소 (upbit/binance) |
| `SYMBOL` | `KRW-BTC` | 대상 심볼 |
| `TIMEFRAME` | `1m` | 캔들 타임프레임 |
| `POLL_INTERVAL_SEC` | `10` | 폴링 간격(초) |
| `LOOKBACK_CANDLES` | `200` | 조회할 캔들 수 |
| `INITIAL_CASH` | `1000000` | 초기 현금(원, PAPER_TRADE용) |
| `MAX_BUY_AMOUNT` | `100000` | 1회 최대 매수 금액(원) |
| `STOP_LOSS_PCT` | `0.02` | 손절 비율 (2%) |
| `TAKE_PROFIT_PCT` | `0.03` | 익절 비율 (3%) |
| `MAX_DAILY_LOSS` | `50000` | 일 최대 손실 한도(원) |
| `UPBIT_ACCESS_KEY` | `` | 업비트 Access Key (주문/잔고 조회 시 필요) |
| `UPBIT_SECRET_KEY` | `` | 업비트 Secret Key |
| `TELEGRAM_BOT_TOKEN` | `` | Telegram Bot Token (선택) |
| `TELEGRAM_CHAT_ID` | `` | Telegram Chat ID (선택) |
| `LOG_LEVEL` | `INFO` | 로그 레벨 |

> **참고**: `DETECT_ONLY` 모드에서는 API 키 없이도 시세 조회 및 신호 감지가 가능합니다.

## 실행 흐름

```
앱 시작
  └─ 환경변수 로드
  └─ 거래소 클라이언트 초기화 (Upbit REST)
  └─ SQLite DB 초기화
  └─ 전략 초기화 (MA Cross + RSI)
  └─ 리스크 매니저 초기화
  └─ 폴링 루프 시작 (interval=10s)
       ├─ 캔들 200개 조회 (1분봉)
       ├─ DB 저장 (중복 무시)
       ├─ MA(5/20) 크로스 판단
       ├─ RSI(14) 과매수/과매도 판단
       ├─ 신호 발생 시:
       │    ├─ DB 저장 (signals 테이블)
       │    ├─ 콘솔/파일 로그 출력
       │    └─ Telegram 알림 (설정 시)
       └─ 다음 주기 대기
```

## 전략 설명

### MA 크로스오버 (MACrossStrategy)

- 단기 MA(5) > 장기 MA(20) 로 전환 → **BUY** (골든크로스)
- 단기 MA(5) < 장기 MA(20) 로 전환 → **SELL** (데드크로스)

### RSI (RSIStrategy)

- RSI(14) < 30 에서 30 이상으로 회복 → **BUY** (과매도 반등)
- RSI(14) > 70 에서 70 이하로 하락 → **SELL** (과매수 조정)

## 테스트 실행

```bash
# 전체 테스트
pytest

# 커버리지 포함
pytest --cov=app tests/

# 특정 파일만
pytest tests/test_strategies.py -v
```

## 실거래 전 체크리스트

실거래(`LIVE_TRADE`) 모드 활성화 전 반드시 확인:

- [ ] DETECT_ONLY 모드로 최소 1주일 이상 신호 검증
- [ ] PAPER_TRADE 모드로 수익/손실 패턴 확인
- [ ] API 키 권한 최소화 (주문만, 출금 불가)
- [ ] 최대 매수 금액 보수적으로 설정
- [ ] 손절 비율 설정 확인 (권장: 2~3%)
- [ ] 일 최대 손실 한도 설정 확인
- [ ] 서버 시간 동기화 확인
- [ ] 네트워크 안정성 확인
- [ ] 거래소 API 레이트 리밋 확인

> **경고**: 자동 매매는 원금 손실 위험이 있습니다. 반드시 소액으로 시작하세요.

## 향후 로드맵

### Phase 2
- [ ] PAPER_TRADE 모드 완성 (현재 기초 구현)
- [ ] WebSocket 실시간 시세 수신
- [ ] 볼린저 밴드 전략 고도화
- [ ] Telegram 알림 연동
- [ ] 백테스트 엔진

### Phase 3
- [ ] Binance 거래소 연동
- [ ] 복수 심볼 동시 감시
- [ ] 전략 조합 (AND/OR 로직)
- [ ] Docker Compose 프로덕션 설정
- [ ] 웹 대시보드 (FastAPI + React)

## 라이선스

MIT
