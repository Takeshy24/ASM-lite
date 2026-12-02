import sys
import json
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from streamlit.testing.v1 import AppTest


def fixture(path, token=None, method='GET', payload=None, binary=False):
    role = token or 'Administrador'
    if path == '/api/auth/login':
        return {'access_token':'Analista'}
    if path == '/api/auth/me':
        return {'username':'test','full_name':'Usuario de prueba','role':role}
    if path == '/api/research/tranco/ai':
        base=ROOT/'backend/app/data/tranco'
        return {'report':json.loads((base/'ai_report.json').read_text(encoding='utf-8')), 'historical_test_examples':json.loads((base/'test_examples.json').read_text(encoding='utf-8'))}
    if path == '/api/research/tranco':
        return json.loads((ROOT/'backend/app/data/tranco/study.json').read_text(encoding='utf-8'))
    if path.startswith('/api/asm/dashboard'):
        return {'assets_total':0,'findings_open':0,'certificates_expiring':0,'review_queue':0,'severity':{'Alta':0,'Media':0},'trend':[], 'surface_by_domain':[],'measurement':{'source':'Fixture de prueba'},'last_scan':None}
    if path == '/api/system/status':
        return {'api':{'status':'ok'}}
    if path == '/api/ml/overview':
        return {'datasets':[],'runs':[]}
    if path == '/api/automation/settings':
        return {'enabled':False,'create_tickets':False}
    return []


class StreamlitTests(unittest.TestCase):
    def test_login_controls_reach_fastapi_contract(self):
        with patch('streamlit_app.client.request', side_effect=fixture) as client:
            app = AppTest.from_file(str(ROOT/'streamlit_app/app.py')).run(timeout=20)
            self.assertFalse(app.exception)
            app.text_input[0].set_value('analista')
            app.text_input[1].set_value('TestPassword!2026')
            app.button[0].click().run(timeout=20)
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['token'],'Analista')
            self.assertTrue(any(call.args[0] == '/api/auth/login' for call in client.call_args_list))

    def test_all_authorized_pages_render_without_exception(self):
        with patch('streamlit_app.client.request', side_effect=fixture):
            app = AppTest.from_file(str(ROOT/'streamlit_app/app.py'))
            app.session_state['token'] = 'Administrador'
            app.run(timeout=20)
            pages = list(app.radio[0].options)
            for page in pages:
                with self.subTest(page=page):
                    app.radio[0].set_value(page).run(timeout=20)
                    self.assertFalse(app.exception, str(app.exception))

    def test_role_navigation_matches_case_matrix(self):
        with patch('streamlit_app.client.request', side_effect=fixture):
            for role, forbidden in [('Gestor','Administración'),('Analista','Auditoría'),('Auditor','Panorama general')]:
                app=AppTest.from_file(str(ROOT/'streamlit_app/app.py'))
                app.session_state['token']=role
                app.run(timeout=20)
                self.assertFalse(app.exception)
                self.assertNotIn(forbidden,app.radio[0].options)
                if role=='Auditor':self.assertEqual(app.radio[0].options,['Motor IA Tranco','Estudio Tranco','Auditoría'])
