from __future__ import annotations

import json
from typing import List

from pydantic import BaseModel

from examples.build_customized_multi_agents import parse_code
from .data_reader import DataReadAction, ReaderResult
from metagpt.actions import Action
from metagpt.actions.add_requirement import UserRequirement
from metagpt.logs import logger
from metagpt.roles import Role
from metagpt.roles.role import RoleReactMode
from metagpt.schema import Message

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

class AnalyzerResult(BaseModel):
    topic: str = ""
    task_list: List[str] = ""


class QuestionExtendsAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str, data_description: str) -> List[str]:
        prompt = REACT_THINK_PROMPT.format(user_requirement=topic, context=data_description)
        rsp = await self._aask(prompt)
        logger.info(f"[QuesExtend] done. {rsp=}")
        try:
            tasks_list = json.loads(rsp)["thoughts"]
        except Exception as e:
            logger.error(f"[QuesExtend] 转换为任务列表失败")
            raise e
        return tasks_list  # f"QuesExtend成功：{topic}"


class TaskExtender(Role):
    name: str = "B"
    profile: str = "TaskDivider"
    goal: str = "Read the data and give some description"
    constraints: str = "Ensure accuracy and relevance of information"
    language: str = "zh-cn"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._watch([DataReadAction])
        self.set_actions([QuestionExtendsAction])
        self._set_react_mode(RoleReactMode.BY_ORDER.value, len(self.actions))

    async def _think(self) -> int:
        logger.info("Starting task extender think")
        return await super()._think()

    async def _act(self) -> Message:
        logger.info(f"{self._setting}: to do {self.rc.todo}({self.rc.todo.name})")
        todo = self.rc.todo
        msg = self.rc.memory.get(k=1)[0]
        logger.debug("actlog-message:" + str(self.rc.memory.get()))

        if isinstance(todo, QuestionExtendsAction):
            if msg.check_cause_by(DataReadAction) and isinstance(msg.instruct_content, ReaderResult):
                ic = msg.instruct_content
                topic = ic.topic
                data_description = ic.data_description
            else:
                raise Exception("错误的watch")
            task_list = await todo.run(topic, data_description)
            ret = Message(
                content=topic, instruct_content=AnalyzerResult(task_list=task_list, topic=topic), role=self.profile,
                send_to="C",
                cause_by=todo
            )
        else:
            raise Exception("未知动作")
        self.rc.memory.add(ret)
        logger.debug(f"{self._setting}: done {self.rc.todo}({self.rc.todo.name})" + "-actlog-result:" + ret.dump())
        return ret

    async def react(self) -> Message:
        msg = await super().react()
        logger.debug(f"{self.profile} React, msg:" + msg.dump())
        # report = msg.instruct_content
        # self.write_report(report.topic, report.content)
        return msg
