import json
from typing import List

from eda.util import parse_code
from metagpt.actions import Action
from metagpt.logs import logger
from eda.conf import TASK_MAX_RUNNERS


class DataReadAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str):
        logger.info("[DataReadAction] topic={}".format(topic))

        # prompt = PROMPT_TEMPLATE.format(topic=topic, instruction=instruction)
        # rsp = await self._aask(prompt)
        logger.info("[DataReadAction] done")
        return f"读数据成功：{topic}"


# ## 暂未使用 修改 build每一个子任务，并assign
TASK_BUILD_PROMPT = """
You need to divide the task based on topic into max {TASK_MAX_RUNNERS} parts;
# Topic
{topic}
# Your Task
{task}

Output a json following the format:
```json
{{
    "steps": List[str] = "Thoughts on current situation, reflect on how you should proceed to fulfill the task"
}}
```
"""

REACT_THINK_PROMPT = """
You should give a plan to fulfill the user requirements by steps, which should be output an JSON Array.
# User Requirement
{user_requirement}
# Data Description
{context}

Output a json following the format:
```json
{{
    "thoughts": Array[str] = "Every item of array is a thought on current situation, reflect on how you should proceed to fulfill the user requirement step by step"
}}
```
"""


# "state": bool = "Decide whether you need to take more actions to complete the user requirement. Return true if you think so. Return false if you think the requirement has been completely fulfilled."


class QuestionExtendsAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str, data_description: str) -> List[str]:
        prompt = REACT_THINK_PROMPT.format(user_requirement=topic, context=data_description)
        rsp = await self._aask(prompt)
        logger.info(f"[QuesExtend] done. {rsp=}")
        try:
            rsp = parse_code(rsp, "json")
            tasks_list = json.loads(rsp)["thoughts"]
        except Exception as e:
            logger.error(f"[QuesExtend] 转换为任务列表失败")
            raise e
        return tasks_list  # f"QuesExtend成功：{topic}"


class TaskFinalResponse(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self):
        logger.info("[TaskFinalResponse]")


class TaskBuildAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str, task: str):

        ## 暂未使用

        logger.info("[TaskBuildAction] topic={} task={}".format(topic, task))
        prompt = TASK_BUILD_PROMPT.format(TASK_MAX_RUNNERS=TASK_MAX_RUNNERS, topic=topic, task=task)
        rsp = await self._aask(prompt)
        try:
            rsp = parse_code(rsp, "json")
            arr = json.loads(rsp)["steps"]
        except Exception as e:
            logger.error("[TaskBuildAction] 转换为任务列表失败")
            raise e
        logger.info("[TaskBuildAction] done")
        return arr


class TaskRunAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str):
        # prompt = PROMPT_TEMPLATE.format(topic=topic, instruction=instruction)
        # rsp = await self._aask(prompt)
        logger.info("[TaskRunAction] done")
        return f"TaskRunAction：{topic}"
