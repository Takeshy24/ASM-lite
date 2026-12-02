import unittest
from fastapi import HTTPException
from app.main import normalize_domain, PERMISSIONS

class DomainTests(unittest.TestCase):
 def test_normalize(self):
  self.assertEqual(normalize_domain('Example.COM.'),'example.com')
 def test_reject_invalid_domain(self):
  with self.assertRaises(HTTPException): normalize_domain('example.com/path')
  with self.assertRaises(HTTPException): normalize_domain('127.0.0.1')
 def test_rbac_is_least_privilege(self):
  self.assertNotIn('assets',PERMISSIONS['Gestor'])
  self.assertEqual(PERMISSIONS['Auditor'],{'audit'})
 def test_all_case_roles_exist(self):
  self.assertEqual(set(PERMISSIONS),{'Administrador','Analista','Gestor','Auditor'})
if __name__=='__main__': unittest.main()
