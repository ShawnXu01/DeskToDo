"""Read-only estimates for calendar occurrences. See docs/statistics.md."""
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date, time, timedelta
import re

from .calendar_metadata import Category
from .models import RecurrenceType
from .storage import TaskStore


@dataclass(frozen=True)
class Profile:
    name: str
    hours: float
    intensity: float
    prep_hours: float = 0
    lead: int = 0


STUDY = Profile("复习", 1, 1.2)
EXAM = Profile("考试", 2, 1.4, 5, 5)
PROJECT = Profile("项目", 1, 1.3, 5, 10)
RULES = [
    (r"复习|备考|刷题|\b(?:review|revision|study|practice|prep)\b", STUDY),
    (r"期末(?!项目|论文)|\bfinal(?:s| exam)?\b(?! (?:project|paper|report|draft|presentation))", Profile("期末", 2, 1.5, 8, 7)),
    (r"小测|随堂测|\bquiz(?:zes)?\b", Profile("小测", .5, 1.2, 1.5, 2)),
    (r"期中|考试|\b(?:mid[ -]?term|exam)s?\b", EXAM),
    (r"项目|论文|期末项目|期末论文|\b(?:project|paper|mp\d+)\b", PROJECT),
    (r"作业|\b(?:homework|assignment|hw\d*|pset\d*)\b", Profile("作业", 2, 1.1)),
    (r"会议|开会|\bmeeting\b", Profile("会议", 1, .8)),
    (r"上课|讲座|\blecture\b", Profile("课程", 1, .8)),
    (r"购物|采购|\bshopping\b", Profile("购物", .5, .5)),
    (r"提醒|\breminder\b", Profile("提醒", .1, .3)),
]
PATTERNS = [(re.compile(pattern, re.I), profile) for pattern, profile in RULES]
FALLBACK = {
    "exams": EXAM, "考试": EXAM, "projects": PROJECT, "项目": PROJECT,
    "school": Profile("学习", 1, 1.1), "personal": Profile("个人", .5, .7),
    "个人": Profile("个人", .5, .7), "errands": Profile("杂事", .5, .7),
}
DEFAULT = Profile("一般", 1, 1)
MAX_LEAD = max(p.lead for _, p in RULES)


def classify(title: str, category: Category | None) -> Profile:
    title = title.replace("_", " ")
    for pattern, profile in PATTERNS:
        if pattern.search(title):
            return profile
    return FALLBACK.get(category.name.strip().casefold(), DEFAULT) if category else DEFAULT


@dataclass(frozen=True)
class Level:
    label: str
    hours: float
    prep_hours: float
    intensity: float


LEVELS = {
    1: Level("很轻", .25, .25, .6),
    2: Level("较轻", .75, 1, .8),
    3: Level("适中", 2, 3, 1),
    4: Level("较重", 4, 6, 1.25),
    5: Level("很重", 8, 12, 1.5),
}


def plan(title: str, category: Category | None, level: int | None,
         start: time | None = None, end: time | None = None) -> tuple[Profile, str]:
    """Shared by the editor preview, scheduled analytics and undated backlog."""
    profile = classify(title, category)
    manual = LEVELS.get(level)
    if manual:
        # For exams and deadlines the variable work is preparation, not seat time.
        profile = replace(profile, intensity=manual.intensity,
                          prep_hours=manual.prep_hours if profile.lead else 0,
                          hours=profile.hours if profile.lead else manual.hours)
    if start and end:
        minutes = (end.hour - start.hour) * 60 + end.minute - start.minute
        if minutes > 0:
            return replace(profile, hours=minutes / 60), "时段"
    return profile, "估算"


@dataclass(frozen=True)
class Entry:
    title: str
    category: Category
    kind: str
    hours: float
    intensity: float
    source: str
    level: int | None = None

    @property
    def effort(self):
        return self.hours * self.intensity


@dataclass
class Day:
    day: date
    entries: list[Entry] = field(default_factory=list)

    @property
    def count(self):
        return sum(e.source != "准备" for e in self.entries)

    @property
    def hours(self):
        return sum(e.hours for e in self.entries)

    @property
    def effort(self):
        return sum(e.effort for e in self.entries)

    def by_category(self):
        totals = Counter()
        for entry in self.entries:
            totals[entry.category] += entry.effort
        return totals


def _course(title):
    match = re.search(r"\b([a-z]{2,6})[ -]?(\d{2,4})\b", title.replace("_", " "), re.I)
    return "".join(match.groups()).upper() if match else None


def estimate(store: TaskStore, start: date, end: date) -> list[Day]:
    """Include preparation spilling over either boundary, independently of view."""
    if end < start:
        raise ValueError("结束日期不能早于开始日期")
    delta = timedelta(days=MAX_LEAD)
    days = {start + timedelta(days=i): Day(start + timedelta(days=i))
            for i in range((end - start).days + 1)}
    studies = Counter()
    deadlines = []
    first = start - delta
    dates = [first + timedelta(days=i) for i in range((end + delta - first).days + 1)]
    for task in store.iter_active_dated_tasks():
        category = store.calendar.category_for(task)
        profile, source = plan(task.name, category, task.workload_level, task.start_time, task.end_time)
        course = _course(task.name)
        rule = task.recurrence
        if rule.type is RecurrenceType.ONCE:
            occurrences = [rule.date] if first <= rule.date <= end + delta else []
        elif rule.type is RecurrenceType.SPECIFIC_DATES:
            occurrences = {d for d in rule.dates if first <= d <= end + delta}
        else:
            occurrences = dates
        for day in occurrences:
            if not rule.occurs_on(day):
                continue
            if day in days:
                days[day].entries.append(Entry(task.name, category, profile.name, profile.hours,
                                              profile.intensity, source, task.workload_level))
            if profile.name == STUDY.name and course:
                studies[course, day] += profile.hours
            if profile.lead:
                deadlines.append((day, task.id, task.name, category, profile, course, task.workload_level))

    for day, _, title, category, profile, course, level in sorted(deadlines):
        remaining = profile.prep_hours
        window = [day - timedelta(days=i) for i in range(profile.lead, 0, -1)]
        if course and profile.name != PROJECT.name:
            for d in window:
                used = min(remaining, studies[course, d])
                remaining -= used
                # Assign a study session to its nearest upcoming exam only.
                studies.pop((course, d), None)
        if remaining <= 0:
            continue
        total = profile.lead * (profile.lead + 1) / 2
        for weight, d in enumerate(window, 1):
            if d in days:
                days[d].entries.append(Entry(title, category, profile.name, remaining * weight / total,
                                             profile.intensity, "准备", level))
    return list(days.values())


# Counts are intentionally independent of the workload weights and category fallback.
EXAM_TYPES = ("Quiz", "Midterm", "Final", "Other Exams")
EXAM_PATTERNS = [
    re.compile(pattern, re.I) for pattern in (
        r"小测|随堂测|\bquiz(?:zes)?\d*\b",
        r"期中|\bmid(?:[ -]?terms?\d*|\d+|(?=\s+\d))\b",
        r"期末|\bfinals?\d*\b",
        r"考试|测验|托福|雅思|\b(?:exams?\d*|toefl|ielts|gre)\b",
    )
]
NON_EXAM = re.compile(
    r"复习|备考|刷题|提醒|查看|报名|考试时间|成绩|模拟题|项目|论文|"
    r"\b(?:review|revision|study|practice|prep|reminder|registration|results?|grades?|"
    r"schedule|project|paper|report|draft|presentation)\b", re.I
)


def exam_type(title: str) -> str | None:
    title = title.replace("_", " ")
    if not NON_EXAM.search(title):
        for kind, pattern in zip(EXAM_TYPES, EXAM_PATTERNS):
            if pattern.search(title):
                return kind
    return None


@dataclass
class Breakdown:
    counts: Counter = field(default_factory=Counter)
    records: dict[str, list[tuple[date, str]]] = field(default_factory=dict)
    upcoming: list[tuple[date, str]] = field(default_factory=list)


def breakdown(days: list[Day], today: date, exams: bool) -> Breakdown:
    result = Breakdown()
    for day in days:
        for entry in day.entries:
            if entry.source == "准备":
                continue
            group = exam_type(entry.title) if exams else entry.category.name
            if group is None:
                continue
            record = (day.day, entry.title)
            result.records.setdefault(group, []).append(record)
            if day.day <= today:
                result.counts[group] += 1
            else:
                result.upcoming.append(record)
    return result
