#!/usr/bin/env python3
"""
概念热点选股器 V3 - 快速版（跳过千股千评）
"""

import akshare as ak
import pandas as pd
from datetime import datetime
import time
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

# ==================== 配置 ====================

HOT_CONCEPTS_KEYWORDS = [
    # AI/算力/通信
    'CPO', '光模块', 'F5G', '光纤', '服务器', '算力',
    # 芯片/半导体
    '芯片', '半导体', '光刻机',
    # 机器人
    '机器人', '减速器', '电机',
    # 低空经济
    '低空', '飞行汽车', '无人机', 'eVTOL',
    # 电池/新能源（实际返回的名称）
    '电池', 'HJT', 'BC电池', 'TOPCON', '固态电池', '钙钛矿', '钠离子', '硅能源',
    '锂电', '储能', '光伏', '氢能源', '盐湖提锂', '动力电池回收',
    # 其他科技
    '数据要素', '数据确权', '大数据', '云计算',
    '元宇宙', '虚拟现实', '增强现实',
    '自动驾驶', '激光雷达', '智能座舱',
    '工业母机', '高端装备', '智能制造'
]

FILTERS = {
    'concept_min_inflow': 5,
    'stock_min_inflow': 50,
    'score_min': 80,  # 150分满分，80分及格
}

# ==================== 数据获取函数 ====================

def get_concept_flow():
    try:
        df = ak.stock_fund_flow_concept(symbol='即时')
        return ('concept', df)
    except Exception as e:
        return ('concept', None)

def get_individual_flow():
    try:
        df = ak.stock_fund_flow_individual(symbol='即时')
        return ('individual', df)
    except Exception as e:
        return ('individual', None)

def get_lhb_stat():
    try:
        df = ak.stock_lhb_ggtj_sina(symbol='5')
        return ('lhb', df)
    except Exception as e:
        return ('lhb', None)

def get_jgzz():
    try:
        df = ak.stock_lhb_jgzz_sina(symbol='5')
        return ('jgzz', df)
    except Exception as e:
        return ('jgzz', None)

def get_comment():
    """获取千股千评（数据量大，单独获取）"""
    try:
        df = ak.stock_comment_em()
        return ('comment', df)
    except Exception as e:
        return ('comment', None)

# ==================== 主程序 ====================

def main():
    print("=" * 60)
    print(f"概念热点选股器 V3 [{datetime.now().strftime('%Y-%m-%d %H:%M')}]")
    print("=" * 60)
    print()
    
    start_time = time.time()
    
    # 并行获取核心数据（4个接口）
    print("【并行获取数据】")
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(get_concept_flow),
            executor.submit(get_individual_flow),
            executor.submit(get_lhb_stat),
            executor.submit(get_jgzz),
        ]
        
        results = {}
        for future in as_completed(futures):
            key, data = future.result()
            results[key] = data
            if data is not None:
                print(f"  ✅ {key}: {len(data)}条")
            else:
                print(f"  ❌ {key}: 失败")
    
    elapsed = time.time() - start_time
    print(f"\n数据获取完成，用时: {elapsed:.1f}秒")
    print()
    
    # 检查数据
    if results.get('concept') is None or results.get('individual') is None:
        print("核心数据获取失败，退出")
        return
    
    # 步骤1：筛选热点概念（分层策略）
    print("【步骤1】筛选热点概念...")
    df_concept = results['concept']
    df_concept = df_concept[df_concept['净额'] > FILTERS['concept_min_inflow']]
    df_concept = df_concept.sort_values('净额', ascending=False)
    
    hot_concepts = []
    for _, row in df_concept.iterrows():
        concept_name = row['行业']
        
        # 检查是否是科技/新能源概念（加分项）
        is_tech = any(keyword in concept_name for keyword in HOT_CONCEPTS_KEYWORDS)
        
        hot_concepts.append({
            'name': concept_name,
            'inflow': row['净额'],
            'change': row['行业-涨跌幅'],
            'leader': row['领涨股'],
            'is_tech': is_tech,  # 标记是否是科技概念
        })
    
    print(f"  找到 {len(hot_concepts)} 个热点概念")
    tech_count = sum(1 for c in hot_concepts if c['is_tech'])
    print(f"  其中科技/新能源概念: {tech_count}个")
    for i, c in enumerate(hot_concepts[:10], 1):
        tech_tag = "🔥" if c['is_tech'] else ""
        print(f"  {i}. {c['name']} 净流入:{c['inflow']:.1f}亿 {tech_tag}")
    print()
    
    # 步骤2：筛选个股
    print("【步骤2】筛选个股...")
    df_stock = results['individual']
    
    # 转换净额字符串为数字（统一为万）
    def parse_amount(x):
        if isinstance(x, str):
            x = x.replace(',', '')
            if '亿' in x:
                return float(x.replace('亿', '')) * 10000
            elif '万' in x:
                return float(x.replace('万', ''))
        return float(x)
    
    df_stock['净额_万'] = df_stock['净额'].apply(parse_amount)
    df_stock = df_stock[df_stock['净额_万'] > FILTERS['stock_min_inflow']]
    df_stock = df_stock.sort_values('净额_万', ascending=False)
    print(f"  资金流入>{FILTERS['stock_min_inflow']}万的个股: {len(df_stock)}只")
    
    # 获取千股千评数据（用于基本面筛选）
    print("  获取千股千评数据...")
    time.sleep(3)  # 限速
    _, df_comment = get_comment()
    if df_comment is not None:
        print(f"  ✅ 千股千评: {len(df_comment)}条")
    else:
        print(f"  ❌ 千股千评获取失败")
    print()
    
    # 步骤3：匹配龙虎榜、机构、基本面数据
    print("【步骤3】匹配龙虎榜和机构数据...")
    df_lhb = results.get('lhb')
    df_jgzz = results.get('jgzz')
    
    # 打印列名调试
    print(f"  个股数据列: {list(df_stock.columns)}")
    
    # 统一股票代码格式为6位字符串
    def format_code(code):
        return str(code).zfill(6)
    
    merged = []
    for _, stock in df_stock.head(50).iterrows():
        code = format_code(stock.get('股票代码', stock.get('代码', '')))
        name = stock.get('股票简称', stock.get('名称', ''))
        
        # 龙虎榜数据
        lhb_inflow = 0
        if df_lhb is not None:
            df_lhb['股票代码_fmt'] = df_lhb['股票代码'].astype(str).apply(format_code)
            lhb_match = df_lhb[df_lhb['股票代码_fmt'] == code]
            if len(lhb_match) > 0:
                lhb_inflow = lhb_match.iloc[0]['净额']
        
        # 机构数据
        jg_inflow = 0
        if df_jgzz is not None:
            df_jgzz['股票代码_fmt'] = df_jgzz['股票代码'].astype(str).apply(format_code)
            jg_match = df_jgzz[df_jgzz['股票代码_fmt'] == code]
            if len(jg_match) > 0:
                jg_inflow = jg_match.iloc[0]['净额']
        
        # 千股千评数据（基本面）
        pe = 100  # 默认高PE
        comment_score = 50  # 默认中等得分
        if df_comment is not None:
            comment_match = df_comment[df_comment['代码'] == code]
            if len(comment_match) > 0:
                pe = comment_match.iloc[0].get('市盈率', 100)
                comment_score = comment_match.iloc[0].get('综合得分', 50)
        
        # 计算得分（满分150分）
        score = 0
        
        # 1. 资金流 40分
        inflow = float(stock['净额_万'])
        if inflow > 50000:
            score += 40
        elif inflow > 20000:
            score += 35
        elif inflow > 10000:
            score += 30
        else:
            score += 25
        
        # 2. 龙虎榜 20分
        if lhb_inflow > 10000:
            score += 20
        elif lhb_inflow > 5000:
            score += 15
        elif lhb_inflow > 0:
            score += 10
        
        # 3. 机构 20分
        if jg_inflow > 10000:
            score += 20
        elif jg_inflow > 5000:
            score += 15
        elif jg_inflow > 0:
            score += 10
        
        # 4. 基本面 - PE 20分（PE越低越好）
        if 0 < pe < 30:
            score += 20
        elif 0 < pe < 50:
            score += 15
        elif 0 < pe < 100:
            score += 10
        
        # 5. 基本面 - 综合得分 20分
        if comment_score >= 80:
            score += 20
        elif comment_score >= 60:
            score += 15
        elif comment_score >= 40:
            score += 10
        
        if score >= FILTERS['score_min']:
            merged.append({
                '代码': code,
                '名称': name,
                '最新价': stock['最新价'],
                '涨跌幅': stock['涨跌幅'],
                '净流入': inflow,
                '龙虎榜': lhb_inflow,
                '机构': jg_inflow,
                '得分': score,
            })
    
    print(f"  综合评分后: {len(merged)}只股票")
    print()
    
    # 排序输出
    merged.sort(key=lambda x: x['得分'], reverse=True)
    
    # 获取前20股票的新闻（舆情分析）
    print("\n【获取新闻舆情】...")
    for r in merged[:20]:
        code = r['代码']
        try:
            time.sleep(3)  # 限速
            df_news = ak.stock_news_em(symbol=code)
            if len(df_news) > 0:
                # 取最新3条新闻标题
                news_titles = df_news['新闻标题'].head(3).tolist()
                r['新闻'] = news_titles
            else:
                r['新闻'] = []
        except Exception as e:
            r['新闻'] = []
    
    print("=" * 60)
    print("🎯 精选TOP 20 股票")
    print("=" * 60)
    
    for i, r in enumerate(merged[:20], 1):
        print(f"\n{i}. {r['名称']} ({r['代码']})  得分:{r['得分']}")
        print(f"   现价:{r['最新价']} 涨跌:{r['涨跌幅']}")
        print(f"   净流入:{r['净流入']/10000:.1f}万  龙虎榜:{r['龙虎榜']/10000:.1f}万  机构:{r['机构']/10000:.1f}万")
        # 显示新闻
        if r.get('新闻') and len(r['新闻']) > 0:
            print(f"   📰 最新新闻:")
            for j, news in enumerate(r['新闻'][:2], 1):
                print(f"      {j}. {news[:40]}...")
    
    # 保存结果
    output_file = f"/tmp/concept_hot_stocks_{datetime.now().strftime('%Y%m%d')}.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'hot_concepts': hot_concepts[:10],
            'top_stocks': merged[:20]
        }, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ 结果已保存: {output_file}")
    print(f"共筛选出 {len(merged)} 只符合条件的股票")
    print(f"总用时: {time.time() - start_time:.1f}秒")

if __name__ == "__main__":
    main()
