#!/usr/bin/env python

import asyncio
from metagpt.roles.researcher import RESEARCH_PATH, Researcher


async def main():
    data_path = "./input/tianchi_mum_baby.csv" + "和" + "./input/tianchi_mum_baby_trade_history.csv"
    topic = "这是一些淘宝母婴购物数据，请使用探索性数据分析给出一些数据洞察，并给出报告。注意：只能使用给出的数据，但方法可网上搜索。数据文件：" + data_path
    role = Researcher(language="zh-cn")
    await role.run(topic)
    print(f"save report to {RESEARCH_PATH / f'{topic}.md'}.")


if __name__ == "__main__":
    asyncio.run(main())