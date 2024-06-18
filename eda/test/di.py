import asyncio

from metagpt.logs import logger
from metagpt.roles.di.data_interpreter import DataInterpreter
from metagpt.utils.recovery_util import save_history


async def main(requirement: str = ""):
    di = DataInterpreter()
    rsp = await di.run(requirement)
    logger.info(rsp)
    save_history(role=di)


if __name__ == "__main__":
    data_path = "./input/tianchi_mum_baby.csv" + "和" + "./input/tianchi_mum_baby_trade_history.csv"
    requirement = "这是一些淘宝母婴购物数据，请使用探索性数据分析给出一些数据洞察，并给出可视化分析图。数据文件：" + data_path
    asyncio.run(main(requirement))