# quantitative-alchemy

"点金术"量化交易系统 - 基于 Backtrader 的多股轮动回测策略

## 功能

1. **全市场选股过滤** - 自动筛选PE<20、市值>50亿的非ST股票
2. **历史数据获取** - 通过 AKShare 获取A股历史K线数据
3. **多股轮动回测** - Backtrader 多股轮动策略，智能买卖
4. **技术指标** - SMA120均线、RSI、布林带、ATR综合判断

## 策略逻辑

### 买入条件（左侧价值 + 右侧趋势）
- 价格 < 120日均线 × 0.88 (深度价值)
- ATR/价格 > 0.02 (活跃度足够)
- 价格 ≤ 布林下轨 (恐慌买入)
- RSI金叉 (30以下上穿)

### 卖出条件
- 价格 > 120日均线 × 1.12 (右侧趋势)
- RSI超买(>70) 或 价格触及布林上轨

## 使用方法

### 安装依赖
```bash
pip install backtrader akshare pandas openpyxl
```

### 运行回测
```bash
python3 alchemy_trading.py
```

### 自定义参数
在代码中修改：
```python
stock_pool = generate_alchemy_whitelist(top_n=5)  # 选5只股票
start_time = "20190101"  # 回测起始时间
start_cash = 100_0000.0  # 初始资金100万
```

## 输出

- Excel股票池：`alchemy_stock_pool.xlsx`
- 回测收益曲线和交易记录

## 策略参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| ma_period | 120 | 均线周期 |
| buy_pct | 0.88 | 买入线(88%) |
| sell_pct | 1.12 | 卖出线(112%) |
| rsi_period | 14 | RSI周期 |
| rsi_oversold | 30 | RSI超卖线 |
| max_position_pct | 0.15 | 单股上限15% |

## 注意事项

- 需要网络访问A股数据（AKShare）
- 仅供学习研究，不构成投资建议
- 过去业绩不代表未来收益
