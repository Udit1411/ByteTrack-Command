"""Documented DJI-style *synthetic* SRT subset; not a DJI/MAVLink decoder."""
import re
from datetime import timedelta
from .command_schema import Pose,utc
FIELDS={'latitude','longitude','altitude','battery','wind','iso','arrival_delay_ms'}
def parse_mock_srt(text,start):
    if len(text)>200000:raise ValueError('SRT text exceeds local limit')
    blocks=re.split(r'\r?\n\s*\r?\n',text.strip())
    if not 1<=len(blocks)<=500:raise ValueError('Use 1–500 mock SRT records')
    poses=[]
    for block in blocks:
        lines=block.splitlines()
        if len(lines)!=3 or not lines[0].strip().isdigit():raise ValueError('Expected numbered three-line mock SRT block')
        match=re.fullmatch(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*\d{2}:\d{2}:\d{2},\d{3}',lines[1].strip())
        if not match:raise ValueError('Malformed SRT timestamp')
        h,m,s,ms=map(int,match.groups())
        if m>=60 or s>=60:raise ValueError('Invalid SRT clock')
        capture=utc(start)+timedelta(hours=h,minutes=m,seconds=s,milliseconds=ms)
        attrs={}
        for token in lines[2].split():
            if '=' not in token:raise ValueError('Mock telemetry fields must be key=value')
            k,v=token.split('=',1)
            if k not in FIELDS or k in attrs:raise ValueError('Unknown/duplicate telemetry field')
            attrs[k]=float(v)
        if set(attrs)!=FIELDS:raise ValueError('Missing mock telemetry fields')
        delay=attrs.pop('arrival_delay_ms')
        if delay<0 or delay>60000:raise ValueError('Invalid arrival delay')
        if not attrs['iso'].is_integer():raise ValueError('ISO must be integer')
        attrs['iso']=int(attrs['iso'])
        poses.append(Pose(timestamp=capture,arrival=capture+timedelta(milliseconds=delay),**attrs))
    return poses
