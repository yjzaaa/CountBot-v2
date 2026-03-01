import asyncio
import asyncpg

async def query():
    conn = await asyncpg.connect('postgresql://postgres:123456@localhost:5432/cost_allocation')
    
    sql = """
    SELECT DISTINCT bl FROM rate_table 
    WHERE year = 'FY26' AND scenario = 'Budget1'
    ORDER BY bl
    """
    
    rows = await conn.fetch(sql)
    await conn.close()
    
    print("FY26 Budget1 下的所有 BL (业务线):")
    for row in rows:
        print(f"  - {row['bl']}")

asyncio.run(query())
