"""Test-only server with controlled predictions on an actual decoded video."""
import os
from pathlib import Path
import uvicorn
from server.app import create_app
from test_service import StubDetector, make_video
root=Path(os.environ['FIXTURE_ROOT'])
make_video(root/'fixture.mp4')
uvicorn.run(create_app(root/'data',StubDetector),host='127.0.0.1',port=int(os.environ['FIXTURE_PORT']))
