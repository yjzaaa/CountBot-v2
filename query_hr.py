import asyncio
import asyncpg

async def query():
    conn = await asyncpg.connect('postgresql://postgres:123456@localhost:5432/cost_allocation')
    
    sql = """
    SELECT SUM(ABS(cd.amount) * rt.rate_no) as total 
    FROM cost_database cd
    JOIN rate_table rt ON cd.key = rt.key 
       AND cd.year = rt.year 
       AND cd.scenario = rt.scenario 
       AND cd.month = rt.month
    WHERE cd.year = 'FY26' 
      AND cd.scenario = 'Budget1'
      AND cd.function = 'IT Allocation'
      AND rt.bl = 'HR'
    """
    
    rows = await conn.fetch(sql)
    await conn.close()
    
    total = float(rows[0]['total'])
    print(f"FY26 IT 给 HR 的总分摊费用: ¥{total:,.2f}")

asyncio.run(query())
