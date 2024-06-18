from __future__ import annotations

from pydantic import BaseModel

from .task_builder import TaskBuildAction
from metagpt.actions import Action
from metagpt.actions.add_requirement import UserRequirement
from metagpt.logs import logger
from metagpt.roles import Role
from metagpt.roles.role import RoleReactMode
from metagpt.schema import Message


class RunnerResult(BaseModel):
    topic: str = ""
    content: str = ""


class TaskRunAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str):
        # prompt = PROMPT_TEMPLATE.format(topic=topic, instruction=instruction)
        # rsp = await self._aask(prompt)
        logger.info("[TaskRunAction] done")
        return f"TaskRunAction：{topic}"


class TaskRunner(Role):
    name: str = "D"
    profile: str = "TaskRunner"
    goal: str = "Read the data and give some description"
    constraints: str = "Ensure accuracy and relevance of information"
    language: str = "zh-cn"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._watch([TaskBuildAction])
        self.set_actions([TaskRunAction])
        self._set_react_mode(RoleReactMode.BY_ORDER.value, len(self.actions))

    async def _think(self) -> int:
        logger.info(f"Starting {self.profile} think")
        return await super()._think()

    async def _act(self) -> Message:
        logger.info(f"{self._setting}: to do {self.rc.todo}({self.rc.todo.name})")
        todo = self.rc.todo
        msg = self.rc.memory.get(k=1)[0]
        logger.debug("actlog-message:" + str(self.rc.memory.get()))

        if isinstance(todo, TaskRunAction):
            if msg.check_cause_by( TaskBuildAction):
                topic = msg.content
            else:
                raise Exception("错误的watch")
            reader_res = await todo.run(topic)
            ret = Message(
                content=topic, instruct_content=RunnerResult(content=reader_res, topic=topic), role=self.profile,
                send_to="E",cause_by=todo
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