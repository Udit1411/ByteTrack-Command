"""Bounded event-time join. Simulated arrival clock, causal pose, one output per frame."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import timedelta
import time
from .command_schema import Frame,Pose
TOLERANCE_S=2.0
@dataclass
class Aligned:
    frame:Frame
    pose:Pose|None
    status:str
    wait_ms:float
    received:float
    lag_ms:float|None
    received_wall:float

def align_stream(frames:list[Frame],telemetry:list[Pose]|None=None):
    """Replay independent arrival events; finalize at frame-arrival + 2 simulated seconds.
    A pose is eligible only if its capture is <= frame capture and <=2 seconds old,
    and arrival occurs by deadline. Exact duplicate poses collapse; conflicting poses
    at a capture time are unusable. Later arrivals never revise committed frames.
    Frames sorted by capture for deterministic downstream dwell semantics.
    """
    poses=list(telemetry or [])+[f.pose for f in frames if f.pose]
    # Capture order is a contract. Out-of-order arrival is supported, capture duplicates rejected.
    ordered=sorted(frames,key=lambda f:f.timestamp)
    if len({f.timestamp for f in ordered})!=len(ordered):raise ValueError('Duplicate frame capture timestamps')
    events=sorted(poses,key=lambda p:(p.arrival,p.timestamp))
    position=0
    known={}
    for f in ordered:
        begin=time.perf_counter();wall=time.time()
        arr=f.arrival or f.timestamp
        deadline=arr+timedelta(seconds=TOLERANCE_S)
        # Watermark progresses in capture order; frame uses only causally arrived data.
        # Re-scan only newly visible events; filter by deadline for out-of-order arrivals.
        while position<len(events) and events[position].arrival<=deadline:
            p=events[position];position+=1
            key=p.timestamp;known.setdefault(key,[])
            if p not in known[key]:known[key].append(p)
        fresh=[];ambiguous=False
        for ts,group in known.items():
            if ts>f.timestamp or (f.timestamp-ts).total_seconds()>TOLERANCE_S:continue
            eligible=[p for p in group if p.arrival<=deadline]
            if not eligible:continue
            # Same capture may have duplicate arrivals but equal content.
            vals={tuple(p.model_dump(exclude={'arrival'}).items()) for p in eligible}
            if len(vals)>1:ambiguous=True;continue
            fresh.append(min(eligible,key=lambda p:p.arrival))
        p=max(fresh,key=lambda p:p.timestamp) if fresh else None
        if p:
            status='matched';lag=(f.timestamp-p.timestamp).total_seconds()*1000
        else:
            lag=None
            if ambiguous:status='conflicting'
            elif any(ts<=f.timestamp and any(p.arrival<=deadline for p in group) for ts,group in known.items()):status='stale'
            else:status='missing'
        yield Aligned(f,p,status,TOLERANCE_S*1000,begin,lag,wall)
