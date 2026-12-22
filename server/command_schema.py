"""Typed ingestion contract for an accelerated synthetic drone replay."""
from __future__ import annotations
from datetime import datetime,timezone
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator
import shlex,re

def utc(v:datetime)->datetime:
    if v.utcoffset() is None:raise ValueError('Timestamp must contain a timezone')
    return v.astimezone(timezone.utc)
class Pose(BaseModel):
    timestamp: datetime
    arrival: datetime
    latitude: float=Field(ge=-90,le=90)
    longitude: float=Field(ge=-180,le=180)
    altitude: float=Field(ge=0,le=150)
    battery: float=Field(ge=0,le=100)
    wind: float=Field(ge=0,le=100)
    iso: int=Field(ge=50,le=12800)
    _utc=field_validator('timestamp','arrival')(utc)
    @model_validator(mode='after')
    def valid_arrival(self):
        if self.arrival<self.timestamp:raise ValueError('Telemetry cannot arrive before capture')
        return self
class Entity(BaseModel):
    kind: Literal['person','vehicle','gate','hazard']
    key: str=Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_-]+$')
    state: Literal['present','entry','exit','open','closed','smoke','fire','spill','breach']='present'
    authorized: bool|None=None
    color: str|None=Field(default=None,max_length=32)
    vehicle_type: str|None=Field(default=None,max_length=32)
    clothing_color: str|None=Field(default=None,max_length=32)
    observed_items: list[str]=Field(default_factory=list,max_length=6)
    confidence: float=Field(default=1,ge=0,le=1)
    @model_validator(mode='after')
    def valid_state(self):
        allowed={'person':{'present','entry','exit','breach'},'vehicle':{'present','entry','exit'},'gate':{'open','closed'},'hazard':{'smoke','fire','spill'}}
        if self.state not in allowed[self.kind]:raise ValueError(f'Invalid state for {self.kind}')
        if self.authorized is not None and self.kind!='vehicle':raise ValueError('Authorization is only a simulated vehicle attribute')
        return self
class Frame(BaseModel):
    timestamp: datetime
    arrival: datetime|None=None
    caption: str=Field(min_length=1,max_length=500)
    entities: list[Entity]=Field(default_factory=list,max_length=20)
    pose: Pose|None=None # Back-compatible inline pose; adapter splits into independent arrivals.
    _timestamp=field_validator('timestamp')(utc)
    @field_validator('arrival')
    @classmethod
    def arrival_utc(cls,v):return utc(v) if v else None
    @model_validator(mode='after')
    def valid_frame(self):
        if self.arrival and self.arrival<self.timestamp:raise ValueError('Frame cannot arrive before capture')
        return self

def parse_entities(f:Frame):
    """Structured source wins. Controlled caption tags are an explicit fallback, not a VLM."""
    entities=f.entities
    source='structured' if entities else 'none'
    if not entities:
        tags=re.findall(r'\[entity\s+([^\]]+)\]',f.caption,re.I)
        if tags:
            source='caption_tags'
            entities=[]
            for tag in tags:
                data={}
                for token in shlex.split(tag):
                    if '=' not in token:raise ValueError('Malformed entity tag')
                    key,value=token.split('=',1)
                    if key not in Entity.model_fields or key in data:raise ValueError('Unknown or repeated entity tag attribute')
                    data[key]=value.split(',') if key=='observed_items' else value
                entities.append(Entity.model_validate(data))
    distinct={}
    for e in entities:
        k=(e.kind,e.key)
        if k in distinct and distinct[k]!=e:raise ValueError('Conflicting duplicate entity observation')
        distinct[k]=e
    return list(distinct.values()),source

class Start(BaseModel):
    scenario:Literal['routine','loiter','breach','hazard','vehicle','gate','fault','outage','all','wind','escalation','daytime']='all'
    rate:float=Field(default=.45,ge=.1,le=5)
class CustomPatrol(BaseModel):
    frames:list[Frame]=Field(min_length=1,max_length=120)
    rate:float=Field(default=.45,ge=.1,le=5)
class StreamPatrol(BaseModel):
    frames:list[Frame]=Field(min_length=1,max_length=120)
    telemetry:list[Pose]=Field(default_factory=list,max_length=500)
    rate:float=Field(default=.45,ge=.1,le=5)
class SRTPatrol(BaseModel):
    frames:list[Frame]=Field(min_length=1,max_length=120)
    srt:str=Field(min_length=1,max_length=200000)
    start:datetime
    rate:float=Field(default=.45,ge=.1,le=5)
    _utc=field_validator("start")(utc)
class Query(BaseModel):
    question:str=Field(min_length=1,max_length=400)
    patrol:str|None=None
    zone:str|None=None
    topic:str|None=None # Explicit context for follow-up; only recognized topics accepted.
    start:datetime|None=None
    end:datetime|None=None
    @field_validator('start','end')
    @classmethod
    def date_utc(cls,v):return utc(v) if v else None
class Decision(BaseModel):
    approve:bool
    request_id:str|None=None

def zone(p):
    from .command_map import site_zone
    return site_zone(p)
