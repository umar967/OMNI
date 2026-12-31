"""Voluntary product feedback. No survey data goes to the persona or model."""
import os
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import JSON, bindparam, text

from . import auth

router = APIRouter()
Rating = Annotated[int, Field(ge=1, le=5)]
Note = Annotated[str, Field(max_length=2000)]


class Survey(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)
    overall: Rating
    ease: Rating
    realism: Rating
    usefulness: Rating
    overlooked: Literal['Yes', 'No', 'Partially']
    reuse: Literal['Yes', 'No', 'Maybe']
    recommend: int = Field(ge=0, le=10)
    pay: Literal['Yes', 'No', 'Depends on pricing']
    monthly_pkr: int | None = Field(default=None, ge=0, le=2147483647)
    improvements: Note = ''
    features: Note = ''
    comments: Note = ''

    @model_validator(mode='after')
    def check_price(self):
        if self.pay == 'No' and self.monthly_pkr is not None:
            raise ValueError('Leave the amount empty when declining.')
        return self


def completed(conn, user):
    return conn.scalar(text("""SELECT count(*) FROM evaluation_runs
        WHERE workspace=:workspace AND status='completed'"""), {'workspace': user['workspace']})


@router.get('/api/survey')
def current(request: Request):
    user = request.state.engineer
    params = {'name': user['username']}
    with auth.engine().connect() as conn:
        last = conn.execute(text("""SELECT answers, submitted_at FROM platform_feedback
            WHERE username=:name ORDER BY submitted_at DESC, id DESC LIMIT 1""").columns(answers=JSON),
            params).mappings().first()
        dismissed = conn.scalar(text('SELECT 1 FROM survey_dismissals WHERE username=:name'), params)
        return dict(latest=dict(last) if last else None,
                    invite=not last and not dismissed and completed(conn, user) >= 3)


@router.post('/api/survey/dismiss')
def dismiss(request: Request):
    with auth.engine().begin() as conn:
        conn.execute(text('INSERT INTO survey_dismissals(username) VALUES (:name) ON CONFLICT DO NOTHING'),
                     {'name': request.state.engineer['username']})
    return {'invite': False}


@router.post('/api/survey', status_code=201)
def submit(request: Request, body: Survey):
    user = request.state.engineer
    with auth.engine().begin() as conn:
        conn.execute(text("""INSERT INTO platform_feedback(id,username,version,evaluations,answers)
            VALUES (:id,:name,:version,:count,:answers)""").bindparams(bindparam('answers', type_=JSON)),
            dict(id=uuid4().hex, name=user['username'], version=os.getenv('OMNI_VERSION','pilot-survey-1'),
                 count=completed(conn,user), answers=body.model_dump()))
    return {'saved': True}


@router.get('/api/admin/surveys')
def responses():
    with auth.engine().connect() as conn:
        rows = conn.execute(text("""SELECT f.username, a.display_name, f.submitted_at,
            f.version, f.evaluations, f.answers FROM platform_feedback f
            JOIN accounts a ON a.username=f.username ORDER BY f.submitted_at DESC, f.id DESC""")
            .columns(answers=JSON)).mappings()
        return [dict(row) for row in rows]
