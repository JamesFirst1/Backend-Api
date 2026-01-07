"""删除 users collection 的 email 索引"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient

async def drop_email_index():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client.heart_voice
    
    try:
        # 删除 email 索引
        result = await db.users.drop_index("email_1")
        print(f"✅ Email索引已删除: {result}")
        
        # 显示当前索引
        indexes = await db.users.index_information()
        print("\n当前索引:")
        for name, info in indexes.items():
            print(f"  - {name}: {info}")
            
    except Exception as e:
        print(f"❌ 错误: {e}")
    finally:
        client.close()

if __name__ == "__main__":
    asyncio.run(drop_email_index())
