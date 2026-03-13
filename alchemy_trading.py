#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
点金术量化交易系统
全市场选股过滤 + 历史数据获取 + Backtrader多股轮动回测策略
"""

import backtrader as bt
import akshare as ak
import pandas as pd
import datetime
import os

# ==============================================================================
# 模块1：全市场选股过滤 (三榜金钻榜)
# ==============================================================================
def generate_alchemy_whitelist(top_n=3):
    """
    从全市场A股中筛选出符合以下条件的股票：
    - 总市值 > 50亿
    - 0 < PE < 20
    - 非ST股票
    仅返回PE最低的 top_n 只具备配置价值的股票池
    """
    print(">>> 步骤 1/3：正在连接东财行情，获取A股基本盘 ...")
    try:
        df = ak.stock_zh_a_spot_em()
    except Exception as e:
        print(f"数据获取失败 : {e}")
        return []

    # 打印列名以便调试
    print(f"获取到 {len(df)} 只股票")
    print(f"列名: {df.columns.tolist()[:10]}...")
    
    # 尝试多种可能的列名
    pe_col = None
    for col in df.columns:
        if '市盈率' in col or 'PE' in col.upper():
            pe_col = col
            break
    
    mv_col = None
    for col in df.columns:
        if '市值' in col or '总市值' in col:
            mv_col = col
            break
    
    name_col = None
    for col in df.columns:
        if '名称' in col or '股票' in col:
            name_col = col
            break
    
    code_col = None
    for col in df.columns:
        if '代码' in col:
            code_col = col
            break
    
    if not all([pe_col, mv_col, name_col, code_col]):
        print(f"无法找到所有需要的列。找到的列: {df.columns.tolist()}")
        return []
    
    # 数据类型转换
    df[pe_col] = pd.to_numeric(df[pe_col], errors='coerce')
    df[mv_col] = pd.to_numeric(df[mv_col], errors='coerce')
    
    # 核心过滤条件
    cond_mv = df[mv_col] > 50_0000_0000  # 市值 > 50亿
    cond_pe = (df[pe_col] > 0) & (df[pe_col] < 20) # 0 < PE < 20
    cond_not_st = ~df[name_col].str.contains('ST|退市', na=False) # 排除ST股票
    
    whitelist = df[cond_mv & cond_pe & cond_not_st].copy()
    
    # 按 PE 从低到高排序
    whitelist = whitelist.sort_values(by=pe_col, ascending=True)
    
    # 选取前 N 只
    pool_df = whitelist.head(top_n)
    
    # 保存到 Excel
    excel_name = "alchemy_stock_pool.xlsx"
    whitelist[[code_col, name_col, pe_col, mv_col]].to_excel(excel_name, index=False)
    print(f"✓ 全市场选股完成！共选出 {len(whitelist)} 只股票。股票池已保存至 {excel_name}")
    print(f"✓ 选取PE最低的 {top_n} 只股票进入轮动池：{pool_df[name_col].tolist()}\n")
    
    # 返回股票代码列表
    return pool_df[code_col].astype(str).str.zfill(6).tolist()

# ==============================================================================
# 模块2：历史K线数据获取
# ==============================================================================
def get_a_share_data(symbol, start_date, end_date):
    """
    获取单只股票的前复权历史日K线数据，并转换为 Backtrader 格式
    """
    try:
        df = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date=start_date, end_date=end_date, adjust="qfq")
        if df is None or df.empty:
            return None
            
        df = df[['日期', '开盘', '最高', '最低', '收盘', '成交量']]
        df.columns = ['datetime', 'open', 'high', 'low', 'close', 'volume']
        df['datetime'] = pd.to_datetime(df['datetime'])
        df.set_index('datetime', inplace=True)
        df = df.astype(float)
        df['openinterest'] = 0.0
        return df
    except Exception as e:
        print(f"[{symbol}] 行情获取失败 : {e}")
        return None

# ==============================================================================
# 模块3：多股轮动策略 (多股轮动)
# ==============================================================================
class MultiStockAlchemyStrategy(bt.Strategy):
    params = (
        ('ma_period', 120),       # 均线周期
        ('buy_pct', 0.88),        # 左侧价值买入线 (88%)
        ('sell_pct', 1.12),       # 右侧趋势卖出线 (112%)
        ('rsi_period', 14),       # RSI周期
        ('rsi_oversold', 30),    # RSI超卖
        ('rsi_overbought', 70),   # RSI超买
        ('boll_period', 20),      # 布林带周期
        ('atr_period', 20),       # ATR周期
        ('atr_threshold', 0.02),  # 活跃度下限阈值
        ('max_position_pct', 0.15), # 单只股票的资金份配上限 15%
    )

    def __init__(self):
        # 初始化各股票的独立技术指标字典
        self.inds = dict()
        for d in self.datas:
            self.inds[d] = dict()
            self.inds[d]['sma120'] = bt.indicators.SimpleMovingAverage(d.close, period=self.p.ma_period)
            self.inds[d]['rsi'] = bt.indicators.RSI_SMA(d.close, period=self.p.rsi_period)
            self.inds[d]['rsi_crossup'] = bt.indicators.CrossUp(self.inds[d]['rsi'], self.p.rsi_oversold)
            self.inds[d]['boll'] = bt.indicators.BollingerBands(d.close, period=self.p.boll_period)
            self.inds[d]['atr'] = bt.indicators.ATR(d, period=self.p.atr_period)

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f'[{dt.isoformat()}] {txt}')

    def next(self):
        total_value = self.broker.getvalue()

        for d in self.datas:
            if len(d) < self.p.ma_period:
                continue

            # 读取各项技术指标和价格
            sma120 = self.inds[d]['sma120'][0]
            rsi = self.inds[d]['rsi'][0]
            rsi_crossup = self.inds[d]['rsi_crossup'][0]
            boll_bot = self.inds[d]['boll'].lines.bot[0]
            boll_top = self.inds[d]['boll'].lines.top[0]
            atr = self.inds[d]['atr'][0]
            current_price = d.close[0]
            stock_code = d._name
            pos = self.getposition(d).size

            # --- 买入条件 (左侧价值 + 右侧趋势) ---
            if pos == 0:
                is_deep_value = current_price < (sma120 * self.p.buy_pct)
                is_active = (atr / current_price) > self.p.atr_threshold
                is_panic = current_price <= boll_bot

                if is_deep_value and is_active and is_panic and rsi_crossup == 1.0:
                    # 按账户总资金的 15% 计算最多买多少股（向下取整100的整数倍）
                    target_cash = total_value * self.p.max_position_pct
                    affordable_shares = int(target_cash / current_price) 
                    buy_lots = (affordable_shares // 100) * 100 

                    if buy_lots > 0:
                        self.log(f'【买入】代码:{stock_code} | 价格:{current_price:.2f} | 数量:{buy_lots}股')
                        self.buy(data=d, size=buy_lots)

            # --- 卖出条件 (右侧趋势 或 超买) ---
            else:
                condition_a_sell = current_price > (sma120 * self.p.sell_pct)
                condition_b_sell = (rsi > self.p.rsi_overbought) or (current_price >= boll_top)

                if condition_a_sell or condition_b_sell:
                    reason = "均线趋势卖出" if condition_a_sell else "布林超买"
                    self.log(f'【卖出】代码:{stock_code} ({reason}) | 价格:{current_price:.2f} | 数量:{pos}股')
                    self.close(data=d)

# ==============================================================================
# 模块4：主程序入口
# ==============================================================================
if __name__ == '__main__':
    print("==================================================")
    print("        ⚔️  点金术量化交易系统  ⚔️")
    print("==================================================\n")

    # 1. 生成符合条件的股票池 (PE最低的前3只)
    stock_pool = generate_alchemy_whitelist(top_n=3)
    
    if not stock_pool:
        print("股票池为空，策略退出。")
        exit()

    # 2. 设置回测时间段 (过去5年)
    start_time = "20190101"
    end_time = datetime.datetime.now().strftime("%Y%m%d")

    # 3. 初始化 Cerebro 引擎
    cerebro = bt.Cerebro()

    print(f">>> 步骤 2/3：正在下载 {stock_pool} 的历史K线数据 ...")
    loaded_stocks = 0
    for code in stock_pool:
        df = get_a_share_data(code, start_time, end_time)
        if df is not None and not df.empty:
            data_feed = bt.feeds.PandasData(dataname=df, name=code)
            cerebro.adddata(data_feed)
            loaded_stocks += 1
            print(f"    - {code} 数据加载成功")
            
    if loaded_stocks == 0:
        print("无数据加载成功，策略退出。")
        exit()

    # 4. 注入策略与资金
    cerebro.addstrategy(MultiStockAlchemyStrategy)

    start_cash = 100_0000.0  # 初始资金 100万
    cerebro.broker.setcash(start_cash)
    cerebro.broker.setcommission(commission=0.0003) # 手续费万三

    print(f"\n>>> 步骤 3/3：策略模拟回测开始 ...\n")
    print(f"【初始总资金】: {start_cash:.2f} 元")
    print("-" * 50)

    # 5. 运行回测
    cerebro.run()

    # 6. 输出结果
    final_cash = cerebro.broker.getvalue()
    print("-" * 50)
    print(f"【期末总资金】: {final_cash:.2f} 元")
    print(f"【账户总收益】: {((final_cash - start_cash) / start_cash * 100):.2f}%")
    print("==================================================")
