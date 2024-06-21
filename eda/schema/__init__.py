from typing import List

from pydantic import BaseModel


class RunnerResult(BaseModel):
    topic: str = ""
    content: str = ""


class TaskBuilderResult(BaseModel):
    topic: str = ""
    current_task: int = 0
    tasks: List[str] = []
    steps: List[str] = []


class TaskFinalResult(BaseModel):
    topic: str = ""
    tasks: List[str] = []
    results: List[str] = []


class ReaderResult(BaseModel):
    topic: str = ""
    data_description: str = ""


class ReporterResult(BaseModel):
    topic: str = ""
    content: str = ""


class AnalyzerResult(BaseModel):
    topic: str = ""
    task_list: List[str] = ""
