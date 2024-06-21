from __future__ import annotations

import json
from typing import List

from pydantic import BaseModel

from metagpt.actions import Action
from metagpt.actions.add_requirement import UserRequirement
from metagpt.logs import logger
from metagpt.roles import Role
from metagpt.roles.role import RoleReactMode
from metagpt.schema import Message
from .task_extends import QuestionExtendsAction, AnalyzerResult

from eda.conf import TASK_MAX_RUNNERS

# todo 修改 build每一个子任务，并assign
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


class TaskBuilderResult(BaseModel):
    topic: str = ""
    tasks: List[str] = []
    steps: List[str] = []


class TaskBuildAction(Action):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def run(self, topic: str, task: str):
        logger.info("[TaskBuildAction] topic={} task={}".format(topic, task))
        prompt = TASK_BUILD_PROMPT.format(TASK_MAX_RUNNERS=TASK_MAX_RUNNERS, topic=topic, task=task)
        rsp = await self._aask(prompt)
        try:
            arr = json.loads(rsp)["steps"]
        except Exception as e:
            logger.error("[TaskBuildAction] 转换为任务列表失败")
            raise e
        logger.info("[TaskBuildAction] done")
        return arr


class TaskBuilder(Role):
    name: str = "C"
    profile: str = "TaskBuilder"
    goal: str = "Read the data and give some description"
    constraints: str = "Ensure accuracy and relevance of information"
    language: str = "zh-cn"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._watch([QuestionExtendsAction])
        self.set_actions([TaskBuildAction])
        self._set_react_mode(RoleReactMode.BY_ORDER.value, len(self.actions))

    async def _think(self) -> int:
        logger.info("Starting task builder think")
        return await super()._think()

    async def _act(self) -> Message:
        logger.info(f"{self._setting}: to do {self.rc.todo}({self.rc.todo.name})")
        todo = self.rc.todo
        msg = self.rc.memory.get(k=1)[0]
        logger.debug("actlog-message:" + str(self.rc.memory.get()))

        if isinstance(todo, TaskBuildAction):
            if msg.check_cause_by(QuestionExtendsAction) and isinstance(msg.instruct_content, AnalyzerResult):
                ic = msg.instruct_content
                topic = ic.topic
                task_list = ic.task_list
            else:
                raise Exception("错误的watch")

            plan = [] # 暂未使用
            #for task in task_list:
            #    task_steps = await todo.run(topic, task)
            #    plan.append(task_steps)

            ret = Message(
                content=topic, instruct_content=TaskBuilderResult(tasks=task_list, steps=plan, topic=topic),
                role=self.profile, send_to="D", cause_by=todo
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
