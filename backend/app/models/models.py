import enum
from datetime import datetime, time


from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    SmallInteger,
    String,
    Time,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.db import Base


class IntPkMixin:
    id: Mapped[int] = mapped_column(primary_key=True)


class NoteStatus(str, enum.Enum):
    active = "active"
    done = "done"
    cancelled = "cancelled"


class User(IntPkMixin, Base):
    """Отдельной регистрации нет: строка появляется
    при первом запросе с telegram_id.

    ``telegram_id`` - id пользователя в Telegram. Уникальный индекс не
    даёт завести двух людей с одним id. На это поле ссылаются заметки
    и напоминания, а не на ``id``.

    ``nickname`` - имя из Telegram, можно не заполнять.

    ``timezone`` - пояс пользователя, например ``Europe/Moscow``.
    «Каждый день в 9:00» и «за 1 день до дедлайна» понимаются по часам
    в этом поясе, а в ``reminders`` записывается уже готовый момент UTC.
    Telegram в ``initData`` пояс не присылает, поэтому поле можно не заполнять.

    ``created_at`` - когда строка появилась в базе.
    """

    __tablename__ = "users"

    telegram_id: Mapped[int] = mapped_column(unique=True, index=True, nullable=False)
    nickname: Mapped[str | None] = mapped_column(default=None)
    timezone: Mapped[str | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Note(IntPkMixin, Base):
    """
    ``user_id`` - ``telegram_id`` пользователя.

    ``title`` - короткий заголовок, до 100 символов.

    ``description`` - описание, необязательное.

    ``deadline_date`` - необязательные дата и время дедлайна, с поясом.
    Без дедлайна нет и предупреждений «за сколько».

    ``status`` - статус из NoteStatus.

    ``created_at`` и ``updated_at`` - когда создали и когда последний
    раз меняли через приложение.
    """

    __tablename__ = "notes"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.telegram_id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(default=None)
    deadline_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    status: Mapped[NoteStatus] = mapped_column(Enum(NoteStatus), default=NoteStatus.active)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class DeadlineAlert(IntPkMixin, Base):
    """Одно предупреждение до дедлайна. Не время отправки, а 'за сколько отправить'.

    ``note_id`` - id заметки.

    ``offset_minutes`` - смещение, за сколько минут до дедлайна напомнить. Например,
    ``0`` - в момент дедлайна, ``180`` - за 3 часа, ``1440`` - за сутки.

    ``uq_note_offset`` запрещает два одинаковых смещения у одной заметки.
    """

    __tablename__ = "deadline_alerts"

    __table_args__ = (
        UniqueConstraint("note_id", "offset_minutes", name="uq_note_offset"),
    )

    note_id: Mapped[int] = mapped_column(
        ForeignKey("notes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    offset_minutes: Mapped[int] = mapped_column(default=0)


class ScheduleMode(str, enum.Enum):
    """Какой из двух видов повтора записан в строке.

    ``at_times`` - в перечисленные часы, например каждый день в 09:00.

    ``interval`` - каждые N минут внутри окна, например с 09:00 до 18:00.

    Оба вида в одной строке хранить нельзя.
    """

    at_times = "at_times"
    interval = "interval"


class Schedule(IntPkMixin, Base):
    """Правило повтора. На заметку максимум одно такое правило.

    ``note_id`` - заметка. Уникальные ``uq_schedule_note`` и индекс по
    ``note_id`` оба не дают второе расписание на ту же заметку.

    ``mode`` - вид повтора из ScheduleMode.

    ``weekdays`` - дни недели одним числом. Пн = 1, Вт = 2, Ср = 4,
    Чт = 8, Пт = 16, Сб = 32, Вс = 64. Нужные дни складываются:
    пн и ср = 5, будни = 31, вся неделя = 127.

    ``remind_at_times`` - время суток, когда слать, для режима ``at_times``:
    например 09:00 и 18:30. Даты здесь нет. Из этих часов и дней недели
    потом считается конкретный момент и пишется в ``reminders.remind_at``.

    ``interval_minutes`` - шаг повтора в минутах для режима ``interval``.

    ``window_start`` и ``window_end`` — с какого и до какого времени
    дня повторять. Конец окна тоже входит в расписание.

    ``ck_schedule_weekdays`` пускает только числа от 1 до 127: ноль дней
    и несуществующий восьмой день записать нельзя.

    ``ck_schedule_mode_fields`` держит режимы порознь. Для ``at_times``
    список ``remind_at_times`` обязателен и не пустой
    (``cardinality`` — сколько времён в списке), а шаг и окно пустые.
    Для ``interval`` обязательны шаг не меньше 15 минут и оба края окна,
    а список часов пустой.
    """

    __tablename__ = "schedules"

    __table_args__ = (
        UniqueConstraint("note_id", name="uq_schedule_note"),
        CheckConstraint(
            "weekdays BETWEEN 1 AND 127",
            name="ck_schedule_weekdays",
        ),
        CheckConstraint(
            """
            (
                mode = 'at_times'
                AND remind_at_times IS NOT NULL
                AND cardinality(remind_at_times) > 0
                AND interval_minutes IS NULL
                AND window_start IS NULL
                AND window_end IS NULL
            )
            OR
            (
                mode = 'interval'
                AND interval_minutes IS NOT NULL
                AND interval_minutes >= 15
                AND window_start IS NOT NULL
                AND window_end IS NOT NULL
                AND remind_at_times IS NULL
            )
            """,
            name="ck_schedule_mode_fields",
        ),
    )

    note_id: Mapped[int] = mapped_column(
        ForeignKey("notes.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    mode: Mapped[ScheduleMode] = mapped_column(
        Enum(ScheduleMode),
        nullable=False,
    )
    weekdays: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    remind_at_times: Mapped[list[time] | None] = mapped_column(ARRAY(Time), default=None)
    interval_minutes: Mapped[int | None] = mapped_column(default=None)
    window_start: Mapped[time | None] = mapped_column(Time, default=None)
    window_end: Mapped[time | None] = mapped_column(Time, default=None)


class ReminderSource(str, enum.Enum):
    """Откуда взялась конкретная отправка.

    ``deadline`` - из предупреждения до дедлайна. После отправки следующую
    такую строку сами не создаём.

    ``schedule`` - из правила повтора. После отправки считается следующий раз.
    """

    deadline = "deadline"
    schedule = "schedule"


class ReminderStatus(str, enum.Enum):
    """На каком шаге отправка.

    ``pending`` - время ещё впереди или уже пора, но сообщение не ушло.

    ``processing`` - воркер взял строку и ещё не закончил.

    ``sent`` - сообщение ушло.

    ``cancelled`` - слать больше не нужно, заметку закрыли или срок пересчитали.
    """

    pending = "pending"
    processing = "processing"
    sent = "sent"
    cancelled = "cancelled"


class Reminder(IntPkMixin, Base):
    """Один конкретный момент, когда пора написать в чат.

    ``note_id`` - заметка.

    ``user_id`` - ``telegram_id`` получателя.

    ``source`` - источник из ReminderSource.

    ``deadline_alert_id`` - какое смещение породило эту отправку.
    Пусто, если это повтор.

    ``schedule_id`` - какое правило повтора породило эту отправку.
    Пусто, если это предупреждение о дедлайне.

    ``remind_at`` - когда слать, всегда в UTC и с поясом.

    ``status`` - статус из ReminderStatus.

    ``sent_at`` - когда отправка реально прошла.

    ``telegram_message_id`` - id сообщения в чате после ответа Telegram.
    Пока ответа нет, поле пустое.

    ``created_at`` - когда строку записали.

    ``ck_reminder_source_fk`` связывает подпись ``source`` с ссылкой.
    Для ``deadline`` заполнен только ``deadline_alert_id``. Для
    ``schedule`` заполнен только ``schedule_id``. Оба сразу или ни одного
    записать нельзя.

    ``ix_reminders_pending_due`` по ``status`` и ``remind_at`` — закладка
    воркера: «ещё не отправлено, и время уже пришло».

    ``uq_reminder_live_deadline_alert`` не даёт двум живым строкам
    (``pending`` или ``processing``) ссылаться на одно и то же смещение.
    Уже отправленные строки этой проверки не мешают.

    ``uq_reminder_live_schedule`` то же для повтора: у одного правила
    только одна ближайшая живая отправка, не пачка на год.
    """

    __tablename__ = "reminders"

    __table_args__ = (
        CheckConstraint(
            """
            (
                source = 'deadline'
                AND deadline_alert_id IS NOT NULL
                AND schedule_id IS NULL
            )
            OR
            (
                source = 'schedule'
                AND schedule_id IS NOT NULL
                AND deadline_alert_id IS NULL
            )
            """,
            name="ck_reminder_source_fk",
        ),

        Index("ix_reminders_pending_due", "status", "remind_at"),
        Index(
            "uq_reminder_live_deadline_alert",
            "deadline_alert_id",
            unique=True,
            postgresql_where=text(
                "status IN ('pending', 'processing') AND deadline_alert_id IS NOT NULL"
            ),
        ),
        Index(
            "uq_reminder_live_schedule",
            "schedule_id",
            unique=True,
            postgresql_where=text(
                "status IN ('pending', 'processing') AND schedule_id IS NOT NULL"
            ),
        ),
    )
    note_id: Mapped[int] = mapped_column(
        ForeignKey("notes.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.telegram_id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source: Mapped[ReminderSource] = mapped_column(
        Enum(ReminderSource),
        nullable=False,
    )
    deadline_alert_id: Mapped[int | None] = mapped_column(
        ForeignKey("deadline_alerts.id", ondelete="CASCADE"),
        default=None,
    )
    schedule_id: Mapped[int | None] = mapped_column(
        ForeignKey("schedules.id", ondelete="CASCADE"),
        default=None,
    )
    remind_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    status: Mapped[ReminderStatus] = mapped_column(
        Enum(ReminderStatus),
        default=ReminderStatus.pending,
        nullable=False,
    )
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=None,
    )
    telegram_message_id: Mapped[int | None] = mapped_column(BigInteger, default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
