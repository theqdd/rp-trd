-- Enable TimescaleDB
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- Candles (hypertable — time-series optimized)
CREATE TABLE IF NOT EXISTS candles (
    time        TIMESTAMPTZ NOT NULL,
    exchange    TEXT        NOT NULL,  -- bybit | mexc
    symbol      TEXT        NOT NULL,  -- ETHUSDT | TONUSDT
    interval    TEXT        NOT NULL,  -- 1m | 5m | 15m | 1h
    open        NUMERIC(20,8) NOT NULL,
    high        NUMERIC(20,8) NOT NULL,
    low         NUMERIC(20,8) NOT NULL,
    close       NUMERIC(20,8) NOT NULL,
    volume      NUMERIC(24,8) NOT NULL,
    PRIMARY KEY (time, exchange, symbol, interval)
);
SELECT create_hypertable('candles', 'time', if_not_exists => TRUE);

-- Trades (наши сделки)
CREATE TABLE IF NOT EXISTS trades (
    id              SERIAL PRIMARY KEY,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    closed_at       TIMESTAMPTZ,
    exchange        TEXT NOT NULL,
    symbol          TEXT NOT NULL,
    side            TEXT NOT NULL,  -- long | short
    status          TEXT NOT NULL DEFAULT 'open',  -- open | closed | cancelled
    strategy        TEXT NOT NULL,  -- range_scalp | breakout | trend | spread_arb | volatility_micro
    entry_price     NUMERIC(20,8),
    exit_price      NUMERIC(20,8),
    sl_price        NUMERIC(20,8),
    tp_price        NUMERIC(20,8),
    size_usdt       NUMERIC(16,4),
    leverage        INTEGER,
    pnl_usdt        NUMERIC(16,4),
    pnl_pct         NUMERIC(8,4),
    exchange_order_id TEXT,
    auto_executed   BOOLEAN DEFAULT FALSE,
    agent_reasoning TEXT
);

-- Signals (сигналы агента)
CREATE TABLE IF NOT EXISTS signals (
    id              SERIAL PRIMARY KEY,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    exchange        TEXT NOT NULL,
    symbol          TEXT NOT NULL,
    side            TEXT NOT NULL,
    strategy        TEXT NOT NULL,
    regime          TEXT NOT NULL,  -- RANGE | SQUEEZE | TREND | VOLATILE
    entry_price     NUMERIC(20,8),
    sl_price        NUMERIC(20,8),
    tp_price        NUMERIC(20,8),
    size_usdt       NUMERIC(16,4),
    leverage        INTEGER,
    rr_ratio        NUMERIC(6,2),
    confidence      NUMERIC(4,2),   -- 0-1, уверенность агента
    status          TEXT DEFAULT 'pending',  -- pending | executed | rejected | expired
    agent_reasoning TEXT,
    trade_id        INTEGER REFERENCES trades(id)
);

-- Balances snapshot (история балансов)
CREATE TABLE IF NOT EXISTS balance_snapshots (
    time        TIMESTAMPTZ DEFAULT NOW(),
    exchange    TEXT NOT NULL,
    currency    TEXT NOT NULL,
    balance     NUMERIC(20,8),
    unrealized_pnl NUMERIC(20,8) DEFAULT 0,
    PRIMARY KEY (time, exchange, currency)
);
SELECT create_hypertable('balance_snapshots', 'time', if_not_exists => TRUE);

-- Spreads (история спредов между биржами)
CREATE TABLE IF NOT EXISTS spreads (
    time            TIMESTAMPTZ NOT NULL,
    symbol          TEXT NOT NULL,
    exchange_a      TEXT NOT NULL,
    exchange_b      TEXT NOT NULL,
    price_a         NUMERIC(20,8),
    price_b         NUMERIC(20,8),
    spread_pct      NUMERIC(8,4),
    PRIMARY KEY (time, symbol, exchange_a, exchange_b)
);
SELECT create_hypertable('spreads', 'time', if_not_exists => TRUE);

-- Agent logs (внутренний монолог агента)
CREATE TABLE IF NOT EXISTS agent_logs (
    id          SERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    symbol      TEXT NOT NULL,
    regime      TEXT,
    action      TEXT NOT NULL,  -- SIGNAL | SKIP | ERROR | CONFIRM | REJECT
    reasoning   TEXT,
    signal_id   INTEGER REFERENCES signals(id)
);

-- Индексы
CREATE INDEX IF NOT EXISTS idx_candles_symbol_interval ON candles (exchange, symbol, interval, time DESC);
CREATE INDEX IF NOT EXISTS idx_trades_status ON trades (status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_signals_status ON signals (status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_agent_logs_symbol ON agent_logs (symbol, created_at DESC);
