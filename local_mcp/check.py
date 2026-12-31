"""Run with OMNI's backend interpreter. Isolate accounts, staging, files and model."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import uvicorn
from Backend.app import auth,storage
from Backend.app.server import app
from Backend.tests.test_accounts import test_engine
from Backend.research.benchmark_m9 import Script,Site


def main(client="client_check.py"):
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        root=Path(tmp)
        shutil.copytree(ROOT/'Backend'/'personas',root/'personas')
        storage.ROOT=root
        auth.engine=lambda: database
        database=test_engine(root)
        with database.begin() as conn:
            auth.create(conn,'test@example.invalid','fixture-sign-in','engineer','legacy')
            if client == 'http_check.py':
                auth.create(conn,'second@example.invalid','fixture-sign-in','engineer','other')
        site=ThreadingHTTPServer(('127.0.0.1',0),Site)
        os.environ['OMNI_PILOT_ORIGIN']=origin=f'http://127.0.0.1:{site.server_port}'
        threading.Thread(target=site.serve_forever,daemon=True).start()
        sock.bind(('127.0.0.1',0))
        backend=f'http://127.0.0.1:{sock.getsockname()[1]}/api/'
        runner=uvicorn.Server(uvicorn.Config(app,log_level='error'))
        worker=threading.Thread(target=runner.run,kwargs={'sockets':[sock]},daemon=True)
        worker.start()
        try:
            for _ in range(200):
                if runner.started: break
                time.sleep(.05)
            assert runner.started
            script=Script(['View details'],'I would like seeing the included accessories.','Includes a rain cover')
            with patch('Backend.agents.gemini_requests.genai.Client') as provider:
                provider.return_value.__enter__.return_value.models.generate_content.side_effect=script
                py=ROOT/'.venv-mcp'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
                subprocess.run([str(py),client,backend,origin],cwd=Path(__file__).parent,check=True,timeout=150)
                assert provider.called and all(call.kwargs.get('api_key')=='synthetic-byok' for call in provider.call_args_list)
                assert not script.errors,script.errors
                assert all('synthetic-byok' not in p.read_text(encoding='utf8') for p in root.rglob('*.json'))
                print('Mock provider, private criteria and credential checks passed.')
        finally:
            runner.should_exit=True
            worker.join(10)
            site.shutdown()
            site.server_close()
            database.dispose()


if __name__=='__main__':
    main()
    main('http_check.py')
