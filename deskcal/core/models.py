"""任务数据模型：日历任务（dated）与无日期任务（floating）。"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field, fields
from datetime import date, datetime, time
from enum import Enum
from typing import Optional


def _extra_fields(model, data: dict) -> dict:
    """保留其他版本写入的扩展字段，避免编辑后丢失。"""
    known = {f.name for f in fields(model) if not f.name.startswith("_") and f.name != "extra_fields"}
    if model is DatedTask:
        known.add("completed_dates")
    return {key: value for key, value in data.items() if key not in known}


class Priority(Enum):
    """持久化的优先级颜色编号。"""

    RED = 1
    GREEN = 2
    ORANGE = 3
    WHITE = 4


class RecurrenceType(Enum):
    ONCE = "once"
    DAILY_RANGE = "daily_range"
    WEEKLY = "weekly"
    SPECIFIC_DATES = "specific_dates"


def _date_to_str(d: date) -> str:
    return d.isoformat()


def _str_to_date(s: str) -> date:
    return date.fromisoformat(s)


@dataclass
class RecurrenceRule:
    """周期规则，4 种类型互斥，构造时按类型校验必填字段。"""

    type: RecurrenceType
    date: Optional[date] = None
    start: Optional[date] = None
    end: Optional[date] = None
    weekdays: Optional[list[int]] = None
    dates: Optional[list[date]] = None

    excluded: list[date] = field(default_factory=list)
    added: list[date] = field(default_factory=list)
    extra_fields: dict = field(default_factory=dict, repr=False)

    _explicit_exceptions: bool = field(default=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.type is RecurrenceType.ONCE and self.date is None:
            raise ValueError("ONCE 类型必须提供 date")
        if self.type is RecurrenceType.DAILY_RANGE and (self.start is None or self.end is None):
            raise ValueError("DAILY_RANGE 类型必须提供 start 和 end")
        if self.type is RecurrenceType.DAILY_RANGE and self.start is not None and self.end is not None:
            if self.start > self.end:
                raise ValueError("DAILY_RANGE 的 start 不能晚于 end")
        if self.type is RecurrenceType.WEEKLY and not self.weekdays:
            raise ValueError("WEEKLY 类型必须提供 weekdays")
        if self.type is RecurrenceType.WEEKLY and self.weekdays is not None:
            if any(w < 1 or w > 7 for w in self.weekdays):
                raise ValueError("weekdays 取值必须是 1(周一)~7(周日)")
        if self.type is RecurrenceType.WEEKLY and self.start is not None and self.end is not None:
            if self.start > self.end:
                raise ValueError("WEEKLY 的 start 不能晚于 end")
        if self.type is RecurrenceType.SPECIFIC_DATES and not self.dates:
            raise ValueError("SPECIFIC_DATES 类型必须提供 dates")

    def occurs_on(self, day: date) -> bool:
        return day in self.added or (day not in self.excluded and self._scheduled(day))

    def move_occurrence(self, source: date, target: date) -> bool:
        if not self.occurs_on(source) or self.occurs_on(target):
            return False
        if self.type is RecurrenceType.ONCE:
            self.date = target
        elif self.type is RecurrenceType.SPECIFIC_DATES:
            self.dates = sorted({target if d == source else d for d in self.dates})
        else:
            self._explicit_exceptions = True
            # Infinite weekly rules cannot be expanded to a finite date list.
            if source in self.added:
                self.added.remove(source)
            else:
                self.excluded.append(source)
            if target in self.excluded:
                self.excluded.remove(target)
            else:
                self.added.append(target)
        return True

    def _scheduled(self, day: date) -> bool:
        if self.type is RecurrenceType.ONCE:
            return day == self.date
        if self.type is RecurrenceType.DAILY_RANGE:
            return self.start <= day <= self.end
        if self.type is RecurrenceType.WEEKLY:
            if self.start is not None and day < self.start:
                return False
            if self.end is not None and day > self.end:
                return False
            return day.isoweekday() in self.weekdays
        if self.type is RecurrenceType.SPECIFIC_DATES:
            return day in self.dates
        raise AssertionError(f"未知的周期类型: {self.type}")

    def to_dict(self) -> dict:
        return {
            **self.extra_fields,
            "type": self.type.value,
            "date": _date_to_str(self.date) if self.date else None,
            "start": _date_to_str(self.start) if self.start else None,
            "end": _date_to_str(self.end) if self.end else None,
            "weekdays": self.weekdays,
            **({"excluded": [d.isoformat() for d in self.excluded]} if self.excluded or self._explicit_exceptions else {}),
            **({"added": [d.isoformat() for d in self.added]} if self.added or self._explicit_exceptions else {}),
            "dates": [_date_to_str(d) for d in self.dates] if self.dates else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RecurrenceRule":
        return cls(
            extra_fields=_extra_fields(cls, data),
            _explicit_exceptions="added" in data or "excluded" in data,
            type=RecurrenceType(data["type"]),
            date=_str_to_date(data["date"]) if data.get("date") else None,
            start=_str_to_date(data["start"]) if data.get("start") else None,
            end=_str_to_date(data["end"]) if data.get("end") else None,
            weekdays=data.get("weekdays"),
            excluded=[_str_to_date(d) for d in data.get("excluded", [])],
            added=[_str_to_date(d) for d in data.get("added", [])],
            dates=[_str_to_date(d) for d in data["dates"]] if data.get("dates") else None,
        )


def _load_workload(data: dict) -> int | None:
    level = data.get("workload_level")
    return level if type(level) is int and 1 <= level <= 5 else None


@dataclass
class DatedTask:
    """挂在日历某天/某些天上的任务。"""

    id: str
    name: str
    priority: Priority
    recurrence: RecurrenceRule
    created_at: datetime
    updated_at: datetime
    _legacy_completed_dates: list[str] | None = field(default=None, repr=False)
    deleted_at: Optional[datetime] = None
    source: str = "local"
    start_time: time | None = None
    end_time: time | None = None
    location: str = ""
    notes: str = ""
    workload_level: int | None = None
    extra_fields: dict = field(default_factory=dict, repr=False)

    @classmethod
    def create(
        cls,
        name: str,
        priority: Priority,
        recurrence: RecurrenceRule,
        *,
        start_time: time | None = None,
        end_time: time | None = None,
        location: str = "",
        notes: str = "",
        workload_level: int | None = None,
    ) -> "DatedTask":
        now = datetime.now()
        return cls(
            id=str(uuid.uuid4()),
            name=name,
            priority=priority,
            recurrence=recurrence,
            created_at=now,
            updated_at=now,
            workload_level=workload_level,
            start_time=start_time,
            end_time=end_time,
            location=location,
            notes=notes,
        )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def soft_delete(self) -> None:
        self.deleted_at = datetime.now()
        self.updated_at = self.deleted_at

    def to_dict(self) -> dict:
        payload = {
            **self.extra_fields,
            "id": self.id,
            "name": self.name,
            "priority": self.priority.value,
            "recurrence": self.recurrence.to_dict(),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
            "source": self.source,
            "workload_level": self.workload_level,
            "start_time": self.start_time.isoformat(timespec="minutes") if self.start_time is not None else None,
            "end_time": self.end_time.isoformat(timespec="minutes") if self.end_time is not None else None,
            "location": self.location,
            "notes": self.notes,
        }
        # Preserve older clients’ data when editing a pre-existing task.
        if self._legacy_completed_dates is not None:
            payload["completed_dates"] = self._legacy_completed_dates
        return payload

    @classmethod
    def from_dict(cls, data: dict) -> "DatedTask":
        return cls(
            extra_fields=_extra_fields(cls, data),
            id=data["id"],
            name=data["name"],
            priority=Priority(data["priority"]),
            recurrence=RecurrenceRule.from_dict(data["recurrence"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            _legacy_completed_dates=data.get("completed_dates"),
            deleted_at=datetime.fromisoformat(data["deleted_at"]) if data.get("deleted_at") else None,
            source=data.get("source", "local"),
            workload_level=_load_workload(data),
            start_time=time.fromisoformat(data["start_time"]) if data.get("start_time") else None,
            end_time=time.fromisoformat(data["end_time"]) if data.get("end_time") else None,
            location=data.get("location") or "",
            notes=data.get("notes") or "",
        )


@dataclass
class FloatingTask:
    """无具体日期的单次待办，独立于日历，不会出现在日历格子里。"""

    id: str
    name: str
    priority: Priority
    created_at: datetime
    updated_at: datetime
    completed: bool = False
    completed_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None
    source: str = "local"
    workload_level: int | None = None
    extra_fields: dict = field(default_factory=dict, repr=False)

    @classmethod
    def create(cls, name: str, priority: Priority, *, workload_level: int | None = None) -> "FloatingTask":
        now = datetime.now()
        return cls(
            id=str(uuid.uuid4()),
            name=name,
            priority=priority,
            created_at=now,
            updated_at=now,
            workload_level=workload_level,
        )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def set_completed(self, completed: bool) -> None:
        self.completed = completed
        self.completed_at = datetime.now() if completed else None
        self.updated_at = datetime.now()

    def soft_delete(self) -> None:
        self.deleted_at = datetime.now()
        self.updated_at = self.deleted_at

    def sort_key(self) -> tuple[bool, int]:
        return (self.completed, self.priority.value)

    def to_dict(self) -> dict:
        return {
            **self.extra_fields,
            "id": self.id,
            "name": self.name,
            "priority": self.priority.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "completed": self.completed,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
            "source": self.source,
            "workload_level": self.workload_level,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "FloatingTask":
        return cls(
            extra_fields=_extra_fields(cls, data),
            id=data["id"],
            name=data["name"],
            priority=Priority(data["priority"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            completed=data.get("completed", False),
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
            deleted_at=datetime.fromisoformat(data["deleted_at"]) if data.get("deleted_at") else None,
            source=data.get("source", "local"),
            workload_level=_load_workload(data),
        )
