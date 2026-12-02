"""Verify central Streamlit engine rendering with the actual archived experiment."""
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
report=json.loads((ROOT/'backend/app/data/tranco/ai_report.json').read_text(encoding='utf-8'))
examples=json.loads((ROOT/'backend/app/data/tranco/test_examples.json').read_text(encoding='utf-8'))
def request(path,*args,**kwargs):
    if path=='/api/auth/me':return {'role':'Administrador','username':'test','full_name':'Test Analyst'}
    if path=='/api/research/tranco/ai':return {'report':report,'historical_test_examples':examples}
    raise AssertionError('Unexpected request '+path)
os.environ['ASM_ENGINE_ONLY']='true'
with patch('streamlit_app.client.request',side_effect=request):
    app=AppTest.from_file(str(ROOT/'streamlit_app/app.py'),default_timeout=30)
    app.session_state['token']='isolated-ui-test'
    app.run()
    assert len(app.exception)==0,app.exception
    assert app.radio[0].value=='Motor IA Tranco'
    assert len(app.metric)==3
    assert len(app.number_input)==2
    print('Streamlit central AI engine: rendered real metrics, training, EDA and inference form.')
