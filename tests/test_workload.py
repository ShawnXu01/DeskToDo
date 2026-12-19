from datetime import date, time, timedelta
import pytest

from deskcal.core.calendar_metadata import DEFAULT_CATEGORY
from deskcal.core.models import DatedTask, Priority, RecurrenceRule, RecurrenceType
from deskcal.core.storage import TaskStore
from deskcal.core.workload import classify, estimate

DUE = date(2027, 1, 3)
ONE = timedelta(days=1)


def add(store, title, day=DUE, **kwargs):
    task = DatedTask.create(title, Priority.WHITE, RecurrenceRule(RecurrenceType.ONCE, day), **kwargs)
    store.add_dated_task(task)
    return task


@pytest.fixture
def store(tmp_path):
    return TaskStore(tmp_path / "tasks.json")


@pytest.mark.parametrize("title,kind", [
    ("ECE340_Final", "期末"), ("MATH 221 final project", "项目"), ("期末论文", "项目"),
    ("CS225 Midterm Review", "复习"), ("HW3", "作业"), ("小测", "小测"),
])
def test_classification(store, title, kind):
    assert classify(title, store.calendar.category(DEFAULT_CATEGORY)).name == kind


def test_cross_year_preparation_and_explicit_time(store):
    task = add(store, "ECE340_Final", start_time=time(9), end_time=time(10, 30))
    original = task.to_dict()
    days = estimate(store, DUE - 7*ONE, DUE)
    assert [d.count for d in days] == [0]*7 + [1]
    assert [d.hours for d in days[:-1]] == pytest.approx([i*8/28 for i in range(1, 8)])
    assert days[-1].effort == 2.25
    assert estimate(store, DUE-7*ONE, DUE-3*ONE) == days[:5]
    assert task.to_dict() == original
    assert not store.file_path.exists()


def test_review_is_used_once_by_nearest_exam(store):
    add(store, "CS 225 review", DUE-ONE, start_time=time(10), end_time=time(12))
    add(store, "CS225_Midterm")
    add(store, "CS-225 Midterm", DUE+ONE)
    add(store, "CS 221 Midterm")
    days = estimate(store, DUE-6*ONE, DUE+ONE)
    assert sum(d.hours for d in days) == pytest.approx(2 + 3*2 + 3 + 5 + 5)
    assert sum(d.count for d in days) == 4
    assert estimate(store, DUE, DUE) == [days[-2]]


def test_categories_recurrence_and_deletion(store):
    task = add(store, "Appointment")
    task.recurrence = RecurrenceRule(RecurrenceType.WEEKLY, weekdays=[DUE.isoweekday()])
    task.recurrence.move_occurrence(DUE, DUE+ONE)
    store.calendar.assign(task, "teal")
    store.soft_delete(add(store, "Final").id)
    days = estimate(store, DUE, DUE+7*ONE)
    assert [d.count for d in days] == [0, 1, 0, 0, 0, 0, 0, 1]
    assert days[1].effort == .35
    assert sum(days[1].by_category().values()) == .35
    store.calendar.set_category("teal", "Exams", True)
    assert estimate(store, DUE+ONE, DUE+ONE)[0].entries[0].kind == "考试"


def test_manual_load_replaces_defaults_for_any_category(store):
    add(store, "ECE311 Quiz", workload_level=1)
    add(store, "ECE340 Midterm", workload_level=5)
    personal = add(store, "搬家", workload_level=5)
    store.calendar.assign(personal, "teal")
    days = estimate(store, DUE - 5*ONE, DUE)
    entries = [entry for d in days for entry in d.entries]
    assert sum(e.hours for e in entries if e.title == "ECE311 Quiz") == pytest.approx(.75)
    assert sum(e.hours for e in entries if e.title == "ECE340 Midterm") == pytest.approx(14)
    assert days[-1].by_category()[store.calendar.category("teal")] == 12
    assert sum(d.count for d in days) == 3
    assert all(e.level == (1 if e.title == "ECE311 Quiz" else 5) for e in entries)


def test_manual_intensity_keeps_duration_and_study_credit(store):
    add(store, "ECE340_Review", DUE-ONE, start_time=time(16), end_time=time(18), workload_level=1)
    add(store, "ECE340 Midterm", workload_level=5)
    days = estimate(store, DUE-5*ONE, DUE)
    assert sum(d.hours for d in days) == pytest.approx(14)
    assert sum(d.effort for d in days) == pytest.approx(2*.6 + 12*1.5)
    review = next(e for e in days[-2].entries if e.source == "时段")
    assert review.hours == 2


def test_level_survives_storage_and_move(store):
    task = add(store, "家事", workload_level=4)
    assert store.move_occurrence(task.id, DUE, DUE + ONE, 0)
    store.load()
    loaded = store.get_task(task.id)
    assert loaded.workload_level == 4
    old = loaded.to_dict()
    del old["workload_level"]
    assert DatedTask.from_dict(old).workload_level is None
    for bad in [True, "2", -1, 6]:
        assert DatedTask.from_dict(dict(old, workload_level=bad)).workload_level is None


def test_breakdown_counts_occurrences_not_preparation(store):
    from deskcal.core.workload import breakdown
    add(store, "ECE340_Mid1", DUE - ONE)
    add(store, "ECE311_quiz1")
    add(store, "ECE311 Final Review")
    add(store, "可查看期末考试时间")
    add(store, "Final Project")
    add(store, "TOEFL")
    add(store, "期末考试", DUE + ONE)
    task = add(store, "Quiz 2")
    task.recurrence = RecurrenceRule(RecurrenceType.DAILY_RANGE, start=DUE-2*ONE, end=DUE)
    task.recurrence.move_occurrence(DUE, DUE + 2*ONE)
    days = estimate(store, DUE-ONE, DUE+ONE)
    exams = breakdown(days, DUE, True)
    assert exams.counts == {"Midterm": 1, "Quiz": 2, "Other Exams": 1}
    assert exams.upcoming == [(DUE+ONE, "期末考试")]
    assert sum(breakdown(days, DUE, False).counts.values()) == 7
    assert not breakdown(days, DUE-2*ONE, True).counts
    assert breakdown(days, DUE+ONE, True).counts["Final"] == 1


@pytest.mark.parametrize("title, expected", [
    ("ECE311_quiz1", "Quiz"), ("QUIZ 2", "Quiz"), ("小测三", "Quiz"),
    ("ECE340-Mid1", "Midterm"), ("Midterm 2", "Midterm"), ("期中考试", "Midterm"),
    ("Final Exam", "Final"), ("期末", "Final"), ("TOEFL", "Other Exams"),
    ("Final Review", None), ("Final Project", None), ("ECE311quiz1", None),
])
def test_exam_title_formats(title, expected):
    from deskcal.core.workload import exam_type
    assert exam_type(title) == expected
