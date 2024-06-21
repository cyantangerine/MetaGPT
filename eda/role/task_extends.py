from __future__ import annotations

from eda.action import DataReadAction
from eda.schema import ReaderResult, AnalyzerResult
from metagpt.logs import logger
from metagpt.roles import Role
from metagpt.roles.role import RoleReactMode
from metagpt.schema import Message
from eda.action import QuestionExtendsAction


class TaskExtender(Role):
    name: str = "B"
    profile: str = "TaskDivider"
    goal: str = "Read the topic and give some tasks"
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
