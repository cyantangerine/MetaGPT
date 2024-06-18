from __future__ import annotations

from pydantic import BaseModel

from .data_reader import DataReadAction, ReaderResult
from metagpt.actions import Action
from metagpt.actions.add_requirement import UserRequirement
from metagpt.logs import logger
from metagpt.roles import Role
from metagpt.roles.role import RoleReactMode
from metagpt.schema import Message

REACT_THINK_PROMPT = """
# User Requirement
{user_requirement}
# Context
{context}

Output a json following the format:
```json
{{
    "thoughts": str = "Thoughts on current situation, reflect on how you should proceed to fulfill the user requirement",
    "state": bool = "Decide whether you need to take more actions to complete the user requirement. Return true if you think so. Return false if you think the requirement has been completely fulfilled."
}}
```
"""

class AnalyzerResult(BaseModel):
    topic: str = ""
    content: str = ""


class QuestionExtendsAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str):
        # prompt = REACT_THINK_PROMPT.format(user_requirement=topic, instruction=instruction)
        # rsp = await self._aask(prompt)
        logger.info("[QuesExtend] done")
        return f"QuesExtend成功：{topic}"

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
            if msg.check_cause_by( DataReadAction):
                topic = msg.content
            else:
                raise Exception("错误的watch")
            reader_res = await todo.run(topic)
            ret = Message(
                content=topic, instruct_content=AnalyzerResult(content=reader_res, topic=topic), role=self.profile,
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