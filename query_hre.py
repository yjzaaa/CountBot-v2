import asyncio
import asyncpg

async def query():
    conn = await asyncpg.connect('postgresql://postgres:123456@localhost:5432/cost_allocation')
    
    # 查 HRE 的总费用
    sql_total = """
    SELECT SUM(ABS(cd.amount) * rt.rate_no) as total 
    FROM cost_database cd
    JOIN rate_table rt ON cd.key = rt.key 
       AND cd.year = rt.year 
       AND cd.scenario = rt.scenario 
       AND cd.month = rt.month
    WHERE cd.year = 'FY26' 
      AND cd.scenario = 'Budget1'
      AND cd.function = 'IT Allocation'
      AND rt.bl = 'HRE'
    """
    
    rows = await conn.fetch(sql_total)
    total = float(rows[0]['total']) if rows[0]['total'] else 0
    print(f"FY26 IT 给 HRE 的总分摊费用: ¥{total:,.2f}")
    
    # 查 HRE 各部门明细
    sql_detail = """
    SELECT 
        rt.cc,
        SUM(ABS(cd.amount) * rt.rate_no) as amount
    FROM cost_database cd
    JOIN rate_table rt ON cd.key = rt.key 
       AND cd.year = rt.year 
       AND cd.scenario = rt.scenario 
       AND cd.month = rt.month
    WHERE cd.year = 'FY26' 
      AND cd.scenario = 'Budget1'
      AND cd.function = 'IT Allocation'
      AND rt.bl = 'HRE'
    GROUP BY rt.cc
    ORDER BY amount DESC
    """
    
    rows = await conn.fetch(sql_detail)
    print("\nHRE 各成本中心分摊明细:")
    print("-" * 50)
    for row in rows:
        print(f"  CC {row['cc']}: ¥{float(row['amount']):,.2f}")

asyncio.run(query())
