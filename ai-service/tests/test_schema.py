import unittest
from pydantic import ValidationError
from app.main import Candidate, Evaluation, enforce_policy
from fastapi import Response, HTTPException
from unittest.mock import patch, MagicMock
from app.main import evaluate


class EvaluationSchemaTests(unittest.TestCase):
    def candidate(self):
        return Candidate(fqdn='a.example.test',category='tecnologia_obsoleta',base_severity='Media',evidence={'server':'Apache/2.2.34'})

    def result(self,**kwargs):
        return Evaluation(categoria='tecnologia_obsoleta',ajuste_severidad=0,explicacion='El banner debe contrastarse con el soporte del proveedor.',evidencia_citada=['server'],recomendacion='Confirmar la versión y planificar actualización.',confianza=.9).model_copy(update=kwargs)

    def test_invalid_citations_retry_once_then_require_review(self):
        chain=MagicMock();chain.invoke.return_value=self.result(evidencia_citada=['invented'])
        with patch('app.main.configured_chain',return_value=chain),self.assertRaises(HTTPException) as exc:
            evaluate(self.candidate(),Response())
        self.assertEqual(exc.exception.status_code,503)
        self.assertEqual(chain.invoke.call_count,2)

    def test_low_confidence_never_changes_severity(self):
        chain=MagicMock();chain.invoke.return_value=self.result(confianza=.6,ajuste_severidad=1)
        with patch('app.main.configured_chain',return_value=chain):result=evaluate(self.candidate(),Response())
        self.assertEqual(result.ajuste_severidad,0)

    def test_category_disagreement_requires_review(self):
        chain=MagicMock();chain.invoke.return_value=self.result(categoria='certificado_expirado',ajuste_severidad=1)
        with patch('app.main.configured_chain',return_value=chain):result=evaluate(self.candidate(),Response())
        self.assertLess(result.confianza,.5)
        self.assertEqual(result.ajuste_severidad,0)

    def test_prompt_and_model_versions_are_returned(self):
        chain=MagicMock();chain.invoke.return_value=self.result()
        response=Response()
        with patch('app.main.configured_chain',return_value=chain):evaluate(self.candidate(),response)
        self.assertEqual(response.headers['X-ASM-Prompt-Version'],'evidence-v2')
        self.assertEqual(len(response.headers['X-ASM-Prompt-SHA256']),64)
    def test_percentage_confidence_is_normalized(self):
        result = Evaluation(categoria="login_expuesto", ajuste_severidad=0, explicacion="Evidencia suficiente en el título observado.", evidencia_citada=["title"], recomendacion="Restringir el acceso administrativo.", confianza=93)
        self.assertEqual(result.confianza, 0.93)

    def test_adjustment_is_limited_to_one_level(self):
        with self.assertRaises(ValidationError):
            Evaluation(categoria="login_expuesto", ajuste_severidad=2, explicacion="Explicación con evidencia suficiente.", evidencia_citada=["title"], recomendacion="Revisar la exposición del panel.", confianza=.9)

    def test_candidate_rejects_unknown_fields(self):
        with self.assertRaises(ValidationError):
            Candidate(fqdn="admin.example.test", evidence={"title":"Admin"}, category="login_expuesto", base_severity="Alta", invented=True)

    def test_login_exposure_policy_never_claims_exploitation(self):
        candidate = Candidate(fqdn="admin.example.test", evidence={"title":"Admin","path":"/admin","http_status":200}, category="login_expuesto", base_severity="Alta")
        raw = Evaluation(categoria="login_expuesto", ajuste_severidad=1, explicacion="Texto inseguro que afirma una vulnerabilidad explotada.", evidencia_citada=["title"], recomendacion="Escalar inmediatamente.", confianza=.99)
        safe = enforce_policy(candidate, raw)
        self.assertEqual(safe.ajuste_severidad, 0)
        self.assertLess(safe.confianza, .85)
        self.assertIn("no demuestra explotación", safe.explicacion)


if __name__ == "__main__":
    unittest.main()
