"""测试意图识别"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath('.'))

from app.services.conversation_ai_service import conversation_ai_service

async def test_intent():
    text = "我想保存一张照片"
    result = await conversation_ai_service._detect_intent(text)
    print(f"\n输入: {text}")
    print(f"意图识别结果: {result}")
    print(f"意图: {result.get('intent')}")
    print(f"置信度: {result.get('confidence')}")

if __name__ == "__main__":
    asyncio.run(test_intent())
