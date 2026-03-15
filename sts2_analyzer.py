#!/usr/bin/env python3
"""
STS2 (Slay the Spire 2) 游戏画面 AI 分析脚本
每30秒截图一次，发给 Claude 分析当前局面并给出建议
"""

import base64
import time
import sys
from datetime import datetime
from io import BytesIO

import mss
import mss.tools
import anthropic
from PIL import Image


# ── 配置 ─────────────────────────────────────────────
INTERVAL_SECONDS = 30          # 截图间隔（秒）
MAX_WIDTH = 1280               # 发给 API 前缩放宽度（减少 token 消耗）
MONITOR_INDEX = 1              # 显示器编号（1 = 主显示器）

SYSTEM_PROMPT = """你是一位 Slay the Spire 2 的专家玩家和策略顾问。
每次我给你发一张游戏截图，请：
1. 描述当前所处的游戏阶段（战斗/地图/商店/休息点/事件等）
2. 分析当前局面（手牌、生命值、意图、遗物等关键信息）
3. 给出具体的操作建议（优先打什么牌、是否使用遗物、如何应对敌人意图等）
4. 如有潜在风险，请特别指出

请用中文回答，简洁直接，重点突出。"""
# ──────────────────────────────────────────────────────


def capture_screenshot() -> bytes:
    """截取屏幕并压缩为 JPEG bytes"""
    with mss.mss() as sct:
        monitor = sct.monitors[MONITOR_INDEX]
        img_mss = sct.grab(monitor)

    img = Image.frombytes("RGB", img_mss.size, img_mss.bgra, "raw", "BGRX")

    # 等比例缩放
    if img.width > MAX_WIDTH:
        ratio = MAX_WIDTH / img.width
        new_size = (MAX_WIDTH, int(img.height * ratio))
        img = img.resize(new_size, Image.LANCZOS)

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def analyze_screenshot(client: anthropic.Anthropic, screenshot_bytes: bytes) -> str:
    """将截图发给 Claude 分析，返回分析文本"""
    image_b64 = base64.standard_b64encode(screenshot_bytes).decode("utf-8")

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": image_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": "请分析当前游戏画面并给出建议。",
                    },
                ],
            }
        ],
    )

    return response.content[0].text


def main():
    print("=" * 60)
    print("  STS2 AI 分析助手")
    print(f"  每 {INTERVAL_SECONDS} 秒自动截图并分析")
    print("  按 Ctrl+C 退出")
    print("=" * 60)

    try:
        api_client = anthropic.Anthropic()  # 读取 ANTHROPIC_API_KEY 环境变量
    except Exception as e:
        print(f"[错误] 初始化 Anthropic 客户端失败: {e}")
        print("请确保设置了 ANTHROPIC_API_KEY 环境变量")
        sys.exit(1)

    round_num = 0
    while True:
        round_num += 1
        now = datetime.now().strftime("%H:%M:%S")
        print(f"\n{'─' * 60}")
        print(f"[{now}] 第 {round_num} 次分析 ...")

        try:
            screenshot = capture_screenshot()
            size_kb = len(screenshot) / 1024
            print(f"  截图完成，大小: {size_kb:.1f} KB，正在分析...")

            analysis = analyze_screenshot(api_client, screenshot)
            print(f"\n📋 AI 分析结果：\n")
            print(analysis)

        except mss.ScreenShotError as e:
            print(f"  [截图错误] {e}")
        except anthropic.APIError as e:
            print(f"  [API 错误] {e}")
        except KeyboardInterrupt:
            raise
        except Exception as e:
            print(f"  [未知错误] {e}")

        print(f"\n⏳ 等待 {INTERVAL_SECONDS} 秒后进行下一次分析...")
        try:
            time.sleep(INTERVAL_SECONDS)
        except KeyboardInterrupt:
            raise


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n已退出 STS2 AI 分析助手。")
