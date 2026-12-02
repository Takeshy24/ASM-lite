import os
import unittest
import json
from unittest.mock import patch, MagicMock
from fastapi import HTTPException
from app.tooling import ct_names, explicit_probe_host, normalize_tls, cli_observe, discovery


class ToolingTests(unittest.TestCase):
    def test_discovery_recovers_known_fixture_names_without_outside_dns(self):
        response=MagicMock()
        response.iter_bytes.return_value=[json.dumps([{'name_value':'a.example.test\nb.example.test\nevil.test'}]).encode()]
        client=MagicMock();client.stream.return_value.__enter__.return_value=response
        factory=MagicMock();factory.return_value.__enter__.return_value=client
        seen=[]
        def resolve(host):
            self.assertIn(host,{'example.test','a.example.test','b.example.test'})
            seen.append(host)
            return ['93.184.216.34']
        with patch.dict(os.environ,{'ASM_CT_ENABLED':'true'}),patch('app.tooling.httpx.Client',factory):
            result=discovery('example.test',lambda h:h,resolve)
        self.assertEqual(set(seen),{'example.test','a.example.test','b.example.test'})
        self.assertTrue(result['complete'])
        self.assertFalse(result['network_probe'])

    def test_disabled_ct_never_opens_http_client(self):
        with patch.dict(os.environ,{'ASM_CT_ENABLED':'false'}),patch('app.tooling.httpx.Client') as client:
            with self.assertRaises(HTTPException):discovery('example.test',lambda h:h,lambda h:[])
            client.assert_not_called()
    def test_ct_removes_wildcards_duplicates_and_outside_roots(self):
        names = ct_names('example.test', [{'name_value':'*.a.example.test\nA.EXAMPLE.TEST\nevil-example.test\nexample.test.attacker.test'}])
        self.assertEqual(names, ['a.example.test', 'example.test'])

    def test_discovery_does_not_authorize_active_targets(self):
        with patch.dict(os.environ, {'ASM_LAB_HOST_ALLOWLIST':'approved.example.test'}):
            with self.assertRaises(HTTPException):
                explicit_probe_host('discovered.example.test', lambda host: host)

    def test_testssl_normalization_does_not_claim_unsupported_protocol(self):
        result = normalize_tls([{'id':'TLS1','finding':'not offered','severity':'OK'},
                                {'id':'TLS1_1','finding':'offered (deprecated)','severity':'MEDIUM'},
                                {'id':'cert_expirationStatus','finding':'expired','severity':'CRITICAL'}])
        self.assertTrue(result['expired'])
        self.assertEqual(result['legacy_protocols'], ['TLS1_1'])

    def test_missing_vendor_tools_produce_no_subprocess(self):
        with patch.dict(os.environ, {'ASM_LAB_HOST_ALLOWLIST':'a.example.test'}), patch('app.tooling.shutil.which', return_value=None), patch('app.tooling.subprocess.run') as runner:
            with self.assertRaises(HTTPException) as exc:
                cli_observe('a.example.test', 443, lambda h:h, lambda h:['93.184.216.34'])
            self.assertEqual(exc.exception.status_code,503)
            runner.assert_not_called()
