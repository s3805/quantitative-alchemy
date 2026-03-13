# Skill: quantitative-alchemy

## 触发条件

用户请求运行"点金术"量化交易系统或类似需求：
- "运行点金术"
- "量化回测"
- "多股轮动策略"
- "Backtrader回测"

## 执行步骤

1. **检查环境**
   - 确认已安装必要库：`backtrader`, `akshare`, `pandas`, `openpyxl`
   - 如未安装，提示用户安装

2. **运行策略**
   - 执行：`python3 ~/.openclaw/workspace/skills/quantitative-alchemy/alchemy_trading.py`

3. **输出结果**
   - 显示选股结果
   - 显示回测收益
   - 展示交易记录

## 核心功能

| 模块 | 功能 |
|------|------|
| 选股过滤 | PE<20, 市值>50亿, 非ST |
| 数据获取 | AKShare历史K线 |
| 策略逻辑 | 均线+RSI+布林带+ATR综合判断 |
| 回测引擎 | Backtrader多股轮动 |

## 示例

用户："运行点金术"

执行：
```
python3 ~/.openclaw/workspace/skills/quantitative-alchemy/alchemy_trading.py
```

输出：
- 选股结果（PE最低的3只）
- 回测时间范围
- 初始资金
- 期末资金
- 收益率
- 买卖交易记录

## 注意事项

- 需要网络访问A股数据
- 仅供学习研究，不构成投资建议
