from __future__ import annotations

from pydantic import BaseModel

from eda.role.task_builder import TaskFinalResponse
from eda.schema import TaskFinalResult, ReporterResult
from metagpt.actions.research import ConductResearch
from metagpt.logs import logger
from metagpt.roles import Role
from metagpt.roles.researcher import Researcher
from metagpt.roles.role import RoleReactMode
from metagpt.schema import Message




# class ReportAction(Action):
#     def __init__(self, **kwargs):
#         super().__init__(**kwargs)
#
#     async def run(self, topic: str):
#         # prompt = PROMPT_TEMPLATE.format(topic=topic, instruction=instruction)
#         # rsp = await self._aask(prompt)
#         logger.info("[ReportAction] done")
#         return f"ReportAction：{topic}"


class Reporter(Role):
    name: str = "E"
    profile: str = "Reporter"
    goal: str = "Gather information and conduct research"
    constraints: str = "Ensure accuracy and relevance of information"
    language: str = "zh-cn"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._watch([TaskFinalResponse])
        self.set_actions([ConductResearch])
        self._set_react_mode(RoleReactMode.BY_ORDER.value, len(self.actions))

    async def _think(self) -> int:
        logger.info(f"Starting {self.profile} think")
        return await super()._think()

    async def _act(self) -> Message:
        logger.info(f"{self._setting}: to do {self.rc.todo}({self.rc.todo.name})")
        todo = self.rc.todo
        msg = self.rc.memory.get(k=1)[0]
        logger.debug("actlog-message:" + str(self.rc.memory.get()))

        if isinstance(todo, ConductResearch):
            if msg.check_cause_by(TaskFinalResponse) and isinstance(msg.instruct_content, TaskFinalResult):
                ic = msg.instruct_content
                topic = ic.topic
                tasks = ic.tasks
                results = ic.results
            else:
                raise Exception("错误的watch")

            prompt = f'''
                Topic: {topic}\n
            '''
            for i, task in enumerate(tasks):
                prompt += f"{i}. {task} \n{results[i]}"
            res = await todo.run(topic, prompt)
            ret = Message(
                content=topic, instruct_content=ReporterResult(content=res, topic=topic), role=self.profile,
                cause_by=todo
            )
            Researcher.write_report(topic, res, 1, True)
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
