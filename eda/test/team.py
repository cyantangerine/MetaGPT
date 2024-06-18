import asyncio
import typer
from metagpt.logs import logger
from metagpt.roles.researcher import RESEARCH_PATH, Researcher
from metagpt.roles import Engineer
from metagpt.team import Team
from metagpt.roles.di.data_interpreter import DataInterpreter
from metagpt.utils.recovery_util import save_history
from eda.role.evaluator import EvaluationAgent

# app = typer.Typer()
#
#
# @app.command()
async def main(
        idea,  # str = #typer.Argument(..., help="write a function that calculates the product of a list"),
        investment: float = 10,  # typer.Option(default=3.0, help="Dollar amount to invest in the AI company."),
        n_round: int = 5  # typer.Option(default=5, help="Number of rounds for the simulation."),
):
    logger.info(idea)
    di = DataInterpreter()

    team = Team()
    team.hire(
        [
            # Engineer(n_borg=5, use_code_review=False),
            di,
            Researcher(language="zh-cn"),
            EvaluationAgent()
        ]
    )

    team.invest(investment=investment)
    team.run_project(idea)
    await team.run(n_round=n_round)
    save_history(role=di)


if __name__ == '__main__':
    data_path = ("C:/Users/wbx/Desktop/GitHub/metaagent/input/tianchi_mum_baby.csv" + "和"
                 + "C:/Users/wbx/Desktop/GitHub/metaagent/input/tianchi_mum_baby_trade_history.csv")
    topic =  "这是一些淘宝母婴购物数据，请使用探索性数据分析给出一些数据洞察，并给出报告。注意：只能使用给出的数据，但方法可网上搜索。数据文件：" + data_path


    # "请分步求解：log2(2^4 + 8)"
    tasks = [
        asyncio.ensure_future(main(topic))
    ]
    loop = asyncio.get_event_loop()
    loop.run_until_complete(asyncio.wait(tasks))


