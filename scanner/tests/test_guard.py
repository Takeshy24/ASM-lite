import os
import unittest

os.environ["ASM_LAB_ALLOWLIST"] = "lab.example.test"
os.environ["ASM_SCAN_ENABLED"] = "false"
os.environ["ASM_SCANNER_MODE"] = "disabled"

from fastapi import HTTPException
from unittest.mock import patch
from app.main import require_lab_gate, resolve_authorized_host, validate_redirect


class ScannerGuardTests(unittest.TestCase):
    def enable_lab_gate(self):
        os.environ.update({"ASM_SCAN_ENABLED": "true", "ASM_SCANNER_MODE": "laboratory", "ASM_IDS_WINDOW_APPROVED": "true", "ASM_LAB_AUTHORIZATION_REF": "LAB-001", "ASM_FIXED_SOURCE_IP": "127.0.0.1"})

    def test_disabled_scanner_never_accepts_target(self):
        os.environ.update({"ASM_SCAN_ENABLED": "false", "ASM_SCANNER_MODE": "disabled", "ASM_IDS_WINDOW_APPROVED": "", "ASM_LAB_AUTHORIZATION_REF": "", "ASM_FIXED_SOURCE_IP": ""})
        with self.assertRaises(HTTPException) as error:
            require_lab_gate("host.lab.example.test")
        self.assertEqual(error.exception.status_code, 409)

    def test_out_of_scope_target_is_rejected_after_gate(self):
        self.enable_lab_gate()
        with self.assertRaises(HTTPException) as error:
            require_lab_gate("outside.example.test")
        self.assertEqual(error.exception.status_code, 403)

    def test_allowlisted_lab_subdomain_is_accepted(self):
        self.enable_lab_gate()
        self.assertEqual(require_lab_gate("host.lab.example.test"), "host.lab.example.test")

    def test_private_or_metadata_resolution_is_rejected(self):
        self.enable_lab_gate()
        os.environ["ASM_LAB_ALLOW_PRIVATE"] = "false"
        with patch("app.main.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("169.254.169.254", 0))]):
            with self.assertRaises(HTTPException) as error:
                resolve_authorized_host("host.lab.example.test")
        self.assertEqual(error.exception.status_code, 403)

    def test_redirect_outside_scope_is_rejected_before_following(self):
        self.enable_lab_gate()
        with self.assertRaises(HTTPException) as error:
            validate_redirect("https://outside.example.test/admin", "host.lab.example.test")
        self.assertEqual(error.exception.status_code, 403)

    def test_redirect_inside_scope_revalidates_dns(self):
        self.enable_lab_gate()
        os.environ["ASM_LAB_ALLOW_PRIVATE"] = "false"
        with patch("app.main.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]):
            self.assertEqual(validate_redirect("/login", "host.lab.example.test"), "host.lab.example.test")


if __name__ == "__main__":
    unittest.main()
