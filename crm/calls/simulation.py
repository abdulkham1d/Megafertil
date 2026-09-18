"""Scripted fake calls for demoing the CRM without audio (manage.py simulate_call).

Everything here is deterministic given a seed. The dialogue follows the CLAUDE.md
section 6 state machine (GREETING → LISTEN → INTAKE → RULES → QA → CLOSE), the
agent's spoken lines quote real KB entries (kb/seed.py) and rule 6 (AI disclosure)
and rule 8 (Q9 no-guarantee line on every RECOMMEND_PRODUCT close) are respected.
No routing logic lives here: the outcome is an input, chosen by the operator.
"""

from __future__ import annotations

import random
import struct
from dataclasses import dataclass
from datetime import datetime, timedelta

from calls.services import EscalationSpec
from core.choices import CallOutcome, DialogueState, Intent, Speaker
from escalations.models import EscalationReason


@dataclass(frozen=True)
class ScriptTurn:
    speaker: str
    text: str
    state: str
    intent: str = ""
    kb_number: int | None = None
    retrieval_score: float | None = None


# --------------------------------------------------------------------------- scripts
GREETING = {
    "ru": "Здравствуйте! Вы позвонили в Perfect Pharma. С вами говорит виртуальный "
    "консультант, это автоматическая система. Чем могу помочь?",
    "uz": "Assalomu alaykum! Perfect Pharma'ga qo'ng'iroq qildingiz. Siz bilan virtual "
    "maslahatchi gaplashmoqda, bu avtomatik tizim. Sizga qanday yordam bera olaman?",
}

LISTEN = {
    "ru": {
        CallOutcome.RECOMMEND_PRODUCT: "Мы с мужем планируем ребёнка, около восьми месяцев "
        "ничего не получается. Оба здоровы, хотим подготовиться правильно.",
        CallOutcome.ROUTE_REPRODUCTOLOGIST: "Пытаемся уже три года. Анализы сдавали, всё "
        "вроде в норме, но беременности нет.",
        CallOutcome.ROUTE_ANDROLOGIST: "У мужа в спермограмме низкая подвижность, врач "
        "сказал, что это варикоцеле второй степени. Поможет ли ваш комплекс?",
        CallOutcome.ROUTE_DOCTOR_AND_PRODUCT: "Планируем уже больше года, к врачу пока не "
        "ходили и анализы не сдавали. С чего начать?",
        CallOutcome.ESCALATE_HUMAN: "Мне поставили непроходимость маточных труб. Можно ли "
        "принимать Мега Фертил вместо операции?",
        CallOutcome.ESCALATE_QA: "Я принимаю метформин. Можно ли его сочетать с Мега Фертил?",
    },
    "uz": {
        CallOutcome.RECOMMEND_PRODUCT: "Turmush o'rtog'im bilan farzand rejalashtiryapmiz, "
        "sakkiz oycha bo'ldi, hali natija yo'q. Ikkalamiz ham sog'lommiz, to'g'ri tayyorgarlik "
        "ko'rmoqchimiz.",
        CallOutcome.ROUTE_REPRODUCTOLOGIST: "Uch yildan beri urinib ko'ryapmiz. Tahlillar "
        "topshirdik, hammasi normadek, lekin homiladorlik yo'q.",
        CallOutcome.ROUTE_ANDROLOGIST: "Erimning spermogrammasida harakatchanlik past, shifokor "
        "varikotsele ikkinchi daraja dedi. Kompleksingiz yordam beradimi?",
        CallOutcome.ROUTE_DOCTOR_AND_PRODUCT: "Bir yildan ortiq rejalashtiryapmiz, hali "
        "shifokorga bormadik, tahlil ham topshirmadik. Nimadan boshlash kerak?",
        CallOutcome.ESCALATE_HUMAN: "Menga bachadon naylari o'tkazmasligi tashxisi qo'yildi. "
        "Operatsiya o'rniga Mega Fertil ichsam bo'ladimi?",
        CallOutcome.ESCALATE_QA: "Men metformin ichaman. Uni Mega Fertil bilan birga ichsa "
        "bo'ladimi?",
    },
}

# (agent question, caller answer) — factual intake questions only (CLAUDE.md 6.1)
INTAKE = {
    "ru": (
        ("Подскажите, планируете вы оба или кто-то один?", "Оба, я и муж."),
        ("Сколько вам лет и сколько лет партнёру?", "Мне тридцать два, мужу тридцать пять."),
        (
            "Сдавали ли вы уже анализы: спермограмму, УЗИ, гормоны?",
            "Спермограмму сдавали, УЗИ делала, гормоны пока нет.",
        ),
    ),
    "uz": (
        ("Ayting-chi, ikkalangiz rejalashtiryapsizmi yoki bittangiz?", "Ikkalamiz, men va erim."),
        (
            "Siz necha yoshdasiz va turmush o'rtog'ingiz necha yoshda?",
            "Men o'ttiz ikki, erim o'ttiz besh yoshda.",
        ),
        (
            "Tahlillar topshirganmisiz: spermogramma, UZI, gormonlar?",
            "Spermogramma topshirdik, UZI qildim, gormonlar hali yo'q.",
        ),
    ),
}

# Agent verdict line per outcome: (text, kb number the line is grounded on)
VERDICT = {
    "ru": {
        CallOutcome.RECOMMEND_PRODUCT: (
            "По вашей ситуации специалисты рекомендуют прегравидарную подготовку с Мега "
            "Фертил для обоих партнёров.",
            79,
        ),
        CallOutcome.ROUTE_REPRODUCTOLOGIST: (
            "Если регулярная половая жизнь не приводит к беременности больше года, "
            "специалисты рекомендуют консультацию репродуктолога.",
            40,
        ),
        CallOutcome.ROUTE_ANDROLOGIST: (
            "При варикоцеле второй-третьей степени специалисты направляют к урологу-андрологу.",
            77,
        ),
        CallOutcome.ROUTE_DOCTOR_AND_PRODUCT: (
            "Специалисты рекомендуют пройти обследование, а Мега Фертил обеспечит "
            "нутритивную поддержку, пока вы его проходите.",
            82,
        ),
        CallOutcome.ESCALATE_HUMAN: (
            "В такой ситуации нужен профильный специалист. Я передам ваш запрос нашему "
            "консультанту, он перезвонит вам сегодня. По какому номеру удобно?",
            43,
        ),
        CallOutcome.ESCALATE_QA: (
            "Этот вопрос я передам нашему специалисту, он перезвонит вам сегодня. "
            "По какому номеру удобно?",
            None,
        ),
    },
    "uz": {
        CallOutcome.RECOMMEND_PRODUCT: (
            "Sizning holatingizda mutaxassislar ikkala sherik uchun Mega Fertil bilan "
            "homiladorlikka tayyorgarlikni tavsiya qiladi.",
            79,
        ),
        CallOutcome.ROUTE_REPRODUCTOLOGIST: (
            "Agar muntazam jinsiy hayot bir yildan ortiq homiladorlikka olib kelmasa, "
            "mutaxassislar reproduktolog maslahatini tavsiya qiladi.",
            40,
        ),
        CallOutcome.ROUTE_ANDROLOGIST: (
            "Ikkinchi-uchinchi darajali varikotselede mutaxassislar urolog-androlog "
            "shifokorga yo'naltiradi.",
            77,
        ),
        CallOutcome.ROUTE_DOCTOR_AND_PRODUCT: (
            "Mutaxassislar tekshiruvdan o'tishni tavsiya qiladi, Mega Fertil esa shu vaqtda "
            "nutritiv qo'llab-quvvatlashni ta'minlaydi.",
            82,
        ),
        CallOutcome.ESCALATE_HUMAN: (
            "Bunday holatda profil mutaxassisi kerak. So'rovingizni maslahatchimizga "
            "yetkazaman, u bugun sizga qo'ng'iroq qiladi. Qaysi raqamga qulay?",
            43,
        ),
        CallOutcome.ESCALATE_QA: (
            "Bu savolni mutaxassisimizga yetkazaman, u bugun sizga qo'ng'iroq qiladi. "
            "Qaysi raqamga qulay?",
            None,
        ),
    },
}

CALLBACK_REPLY = {"ru": "На этот же номер, спасибо.", "uz": "Shu raqamga, rahmat."}

# (caller question, agent answer, kb number, retrieval score)
QA = {
    "ru": (
        (
            "А на сколько дней хватает одной упаковки?",
            "Одна упаковка из ста восьмидесяти капсул рассчитана ровно на тридцать дней. "
            "На трёхмесячный курс нужно три упаковки на человека.",
            511,
            0.91,
        ),
        (
            "Как хранить препарат?",
            "В сухом месте при температуре не выше двадцати пяти градусов, вне прямых "
            "солнечных лучей.",
            512,
            0.88,
        ),
    ),
    "uz": (
        (
            "Bitta quti necha kunga yetadi?",
            "Bir yuz sakson kapsuladan iborat bitta quti roppa-rosa o'ttiz kunga "
            "mo'ljallangan. Uch oylik kurs uchun har bir kishiga uchta quti kerak.",
            511,
            0.9,
        ),
        (
            "Preparatni qanday saqlash kerak?",
            "Quruq joyda, yigirma besh darajadan yuqori bo'lmagan haroratda, to'g'ridan-to'g'ri "
            "quyosh nuridan uzoqda.",
            512,
            0.87,
        ),
    ),
}

GOODBYE_CALLER = {
    "ru": "Спасибо, всё понятно. До свидания.",
    "uz": "Rahmat, hammasi tushunarli. Xayr.",
}
GOODBYE_AGENT = {
    "ru": "Спасибо за звонок, всего доброго!",
    "uz": "Qo'ng'iroq uchun rahmat, yaxshi qoling!",
}
# Rule 8: RECOMMEND_PRODUCT closes with the KB's own no-guarantee line (Q9).
NO_GUARANTEE_CLOSE = {
    "ru": "Ни один честный специалист не даёт сто процентов гарантии, но мы максимально "
    "повышаем ваши шансы на успех. Спасибо за звонок, всего доброго!",
    "uz": "Hech bir halol mutaxassis yuz foiz kafolat bermaydi, lekin biz muvaffaqiyat "
    "imkoniyatingizni imkon qadar oshiramiz. Qo'ng'iroq uchun rahmat, yaxshi qoling!",
}
VOICEMAIL_GREETING = GREETING

INTAKE_BY_OUTCOME: dict[str, dict] = {
    CallOutcome.RECOMMEND_PRODUCT: {
        "planning": "both",
        "age_female": 32,
        "age_male": 35,
        "months_trying": 8,
        "previous_pregnancies": [],
        "diagnosis": None,
        "tests": {"spermogram": "normal", "ultrasound": "normal", "hormones": None},
        "under_care": False,
        "ivf_planned": False,
    },
    CallOutcome.ROUTE_REPRODUCTOLOGIST: {
        "planning": "both",
        "age_female": 32,
        "age_male": 35,
        "months_trying": 36,
        "previous_pregnancies": [],
        "diagnosis": None,
        "tests": {"spermogram": "normal", "ultrasound": "normal", "hormones": "normal"},
        "under_care": False,
        "ivf_planned": False,
    },
    CallOutcome.ROUTE_ANDROLOGIST: {
        "planning": "both",
        "age_female": 32,
        "age_male": 35,
        "months_trying": 14,
        "previous_pregnancies": [],
        "diagnosis": "varicocele_grade_2",
        "tests": {"spermogram": "low_motility", "ultrasound": None, "hormones": None},
        "under_care": True,
        "ivf_planned": False,
    },
    CallOutcome.ROUTE_DOCTOR_AND_PRODUCT: {
        "planning": "both",
        "age_female": 32,
        "age_male": 35,
        "months_trying": 14,
        "previous_pregnancies": [],
        "diagnosis": None,
        "tests": {"spermogram": None, "ultrasound": None, "hormones": None},
        "under_care": False,
        "ivf_planned": False,
    },
    CallOutcome.ESCALATE_HUMAN: {
        "planning": "both",
        "age_female": 32,
        "age_male": 35,
        "months_trying": 24,
        "previous_pregnancies": [],
        "diagnosis": "tubal_blockage",
        "tests": {"spermogram": None, "ultrasound": "done", "hormones": None},
        "under_care": True,
        "ivf_planned": False,
        "hard_stop": "tubal_blockage",
    },
    CallOutcome.ESCALATE_QA: {
        "planning": "female",
        "age_female": 32,
        "months_trying": 6,
        "previous_pregnancies": [],
        "diagnosis": None,
        "tests": {},
        "under_care": True,
        "ivf_planned": False,
        "unanswered_question": "metformin interaction",
    },
    CallOutcome.NO_ANSWER: {},
    CallOutcome.VOICEMAIL: {},
}

ESCALATION_BY_OUTCOME = {
    CallOutcome.ESCALATE_HUMAN: EscalationSpec(
        reason=EscalationReason.HARD_STOP, notes="tubal blockage stated by caller"
    ),
    CallOutcome.ESCALATE_QA: EscalationSpec(
        reason=EscalationReason.LOW_CONFIDENCE, notes="metformin interaction: no KB entry"
    ),
}

FINAL_STATE_BY_OUTCOME = {
    CallOutcome.NO_ANSWER: "",
    CallOutcome.VOICEMAIL: DialogueState.GREETING,
}


# --------------------------------------------------------------------------- builders
def build_transcript(lang: str, outcome: str, rng: random.Random) -> list[ScriptTurn]:
    """9–11 turns for a handled call; 0 (no answer) or 1 (voicemail) otherwise."""
    if outcome == CallOutcome.NO_ANSWER:
        return []
    if outcome == CallOutcome.VOICEMAIL:
        return [ScriptTurn(Speaker.AGENT, VOICEMAIL_GREETING[lang], DialogueState.GREETING)]

    turns: list[ScriptTurn] = [ScriptTurn(Speaker.AGENT, GREETING[lang], DialogueState.GREETING)]
    turns.append(
        ScriptTurn(
            Speaker.CALLER, LISTEN[lang][outcome], DialogueState.LISTEN, Intent.INTAKE_ANSWER
        )
    )
    n_intake = rng.choice((2, 3))
    for question, answer in INTAKE[lang][:n_intake]:
        turns.append(ScriptTurn(Speaker.AGENT, question, DialogueState.INTAKE))
        turns.append(ScriptTurn(Speaker.CALLER, answer, DialogueState.INTAKE, Intent.INTAKE_ANSWER))

    verdict_text, verdict_kb = VERDICT[lang][outcome]
    turns.append(ScriptTurn(Speaker.AGENT, verdict_text, DialogueState.RULES, kb_number=verdict_kb))

    if outcome in ESCALATION_BY_OUTCOME:
        turns.append(
            ScriptTurn(
                Speaker.CALLER, CALLBACK_REPLY[lang], DialogueState.CLOSE, Intent.INTAKE_ANSWER
            )
        )
        turns.append(ScriptTurn(Speaker.AGENT, GOODBYE_AGENT[lang], DialogueState.CLOSE))
        return turns

    if n_intake == 2:
        caller_q, agent_a, kb_number, score = rng.choice(QA[lang])
        turns.append(
            ScriptTurn(Speaker.CALLER, caller_q, DialogueState.QA, Intent.PRODUCT_QUESTION)
        )
        turns.append(
            ScriptTurn(
                Speaker.AGENT, agent_a, DialogueState.QA, kb_number=kb_number, retrieval_score=score
            )
        )

    turns.append(
        ScriptTurn(Speaker.CALLER, GOODBYE_CALLER[lang], DialogueState.CLOSE, Intent.GOODBYE)
    )
    if outcome == CallOutcome.RECOMMEND_PRODUCT:
        turns.append(
            ScriptTurn(Speaker.AGENT, NO_GUARANTEE_CLOSE[lang], DialogueState.CLOSE, kb_number=9)
        )
    else:
        turns.append(ScriptTurn(Speaker.AGENT, GOODBYE_AGENT[lang], DialogueState.CLOSE))
    return turns


def build_intake(outcome: str) -> dict:
    return dict(INTAKE_BY_OUTCOME[outcome])


def escalation_for(outcome: str) -> EscalationSpec | None:
    return ESCALATION_BY_OUTCOME.get(outcome)


def final_state_for(outcome: str) -> str:
    return FINAL_STATE_BY_OUTCOME.get(outcome, DialogueState.CLOSE)


def turn_timestamps(started_at: datetime, n_turns: int, rng: random.Random) -> list[datetime]:
    """One timestamp per turn, 3–9 s apart, starting 1 s after pickup."""
    stamps: list[datetime] = []
    t = started_at + timedelta(seconds=1)
    for _ in range(n_turns):
        stamps.append(t)
        t += timedelta(seconds=rng.uniform(3, 9))
    return stamps


def silent_wav(seconds: float = 4.0, sample_rate: int = 8000) -> bytes:
    """Minimal PCM16 mono WAV of silence — enough for the admin player to load and seek."""
    n_samples = int(seconds * sample_rate)
    data = b"\x00\x00" * n_samples
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(data),
        b"WAVE",
        b"fmt ",
        16,
        1,  # PCM
        1,  # mono
        sample_rate,
        sample_rate * 2,
        2,
        16,
        b"data",
        len(data),
    )
    return header + data
