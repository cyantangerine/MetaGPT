from __future__ import annotations

from eda.schema import AnalyzerResult, TaskBuilderResult, TaskFinalResult
from metagpt.logs import logger
from metagpt.roles import Role
from metagpt.roles.role import RoleReactMode
from metagpt.schema import Message
from eda.action import TaskBuildAction, QuestionExtendsAction, TaskRunAction, TaskFinalResponse

class TaskBuilder(Role):
    name: str = "C"
    profile: str = "TaskBuilder"
    goal: str = "Read the topic and give some tasks"
    constraints: str = "Ensure accuracy and relevance of information"
    language: str = "zh-cn"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._watch([QuestionExtendsAction, TaskRunAction])  # 回调
        self.set_actions([TaskBuildAction])
        self._set_react_mode(RoleReactMode.BY_ORDER.value, len(self.actions))

        self.topic = ""
        self.task_list = []
        self.task_results = []
        self.current_task_index = 0

    async def _think(self) -> int:
        logger.info("Starting task builder think")
        return await super()._think()

    async def _act(self) -> Message:
        logger.info(f"{self._setting}: to do {self.rc.todo}({self.rc.todo.name})")
        todo = self.rc.todo
        msg = self.rc.memory.get(k=1)[0]
        logger.debug("actlog-message:" + str(self.rc.memory.get()))

        if isinstance(todo, TaskBuildAction):
            # 分配任务
            tasks_complete = False
            if msg.check_cause_by(QuestionExtendsAction) and isinstance(msg.instruct_content, AnalyzerResult):
                ic = msg.instruct_content
                topic = ic.topic
                task_list = ic.task_list

                # 初始化taskinfo
                self.task_list = task_list
                self.topic = topic
                self.task_results = []
                self.current_task_index = 0
                # plan = [] # 暂未使用
                # #for task in task_list:
                # #    task_steps = await todo.run(topic, task)
                # #    plan.append(task_steps)

                # 将第1个task给runner
            elif msg.check_cause_by(TaskRunAction):
                # 任务回调
                result = msg.content
                self.task_results.append(result)
                self.current_task_index += 1
                task_list = self.task_list
                topic = self.topic

                if self.current_task_index == len(self.task_list):
                    tasks_complete = True
                # 将第i个task给runner
            else:
                raise Exception("错误的watch")

            if not tasks_complete:
                ret = Message(
                    content=topic, instruct_content=TaskBuilderResult(
                        tasks=task_list, steps=[], topic=topic, current_task=self.current_task_index),
                    role=self.profile, send_to="D", cause_by=todo
                )
            else:
                ret = Message(
                    content=topic, instruct_content=TaskFinalResult(
                        tasks=task_list, results=self.task_results, topic=topic),
                    role=self.profile, send_to="E", cause_by=TaskFinalResponse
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
