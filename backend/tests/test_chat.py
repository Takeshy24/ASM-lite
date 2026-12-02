import unittest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
from app.chat import ChatInput, register

class ChatTests(unittest.TestCase):
 def setup_handler(self):
  core=MagicMock();core.PERMISSIONS={'Auditor':{'audit'},'Gestor':{'dashboard'}}
  routes={}
  def post(path):
   def decorate(fn):routes[path]=fn;return fn
   return decorate
  core.app.post.side_effect=post
  register(core)
  return core,routes['/api/chat']

 def test_auditor_does_not_receive_dashboard_and_content_is_not_audited(self):
  core,handler=self.setup_handler();db=MagicMock();response=MagicMock();response.json.return_value={'message':{'content':'Audit help'}}
  with patch('app.chat.httpx.post',return_value=response) as provider:
   answer=handler(ChatInput(message='private message',language='en'),MagicMock(),{'uid':1,'role':'Auditor'},db)
  core.dashboard.assert_not_called()
  self.assertTrue(answer['read_only'])
  self.assertNotIn('private message',str(core.audit.call_args_list))
  self.assertIn('English',provider.call_args.kwargs['json']['messages'][0]['content'])

 def test_unavailable_model_fails_honestly_and_is_audited(self):
  import httpx
  core,handler=self.setup_handler()
  with patch('app.chat.httpx.post',side_effect=httpx.ConnectError('offline')),self.assertRaises(HTTPException) as error:
   handler(ChatInput(message='Help'),MagicMock(),{'uid':1,'role':'Auditor'},MagicMock())
  self.assertEqual(error.exception.status_code,503)
  self.assertEqual(core.audit.call_args.args[2],'chat_unavailable')
