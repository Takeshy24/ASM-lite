import copy
import json
import unittest

from app import ml_engine as ml


def sample_rows(n=80):
    # Synthetic data is confined to tests and never inserted into operational DBs.
    return [{'port': str(1000 + i), 'signal': str(i),
             'protocol': 'https' if i % 2 else 'http',
             'severity': 'Alta' if i >= n // 2 else 'Baja'} for i in range(n)]


def fit(data, **overrides):
    args = dict(target='severity', features=['signal', 'protocol'], task='classification',
                test_size=.25, seed=42, objective='Priorizar evidencia revisada', minimum_score=.6)
    return ml.train(data, **(args | overrides))


class MLEngineTests(unittest.TestCase):
    def test_csv_validates_schema_limits_and_missing(self):
        self.assertEqual(ml.read_csv('\ufeffa,b\n1,\n'), [{'a': '1', 'b': None}])
        for content in ('', 'a,a\n1,2', 'a,b\n1,2,3', 'a,b\n', 'a,b\n"broken'):
            with self.subTest(content=content), self.assertRaises(ValueError):
                ml.read_csv(content)

    def test_eda_has_missing_duplicates_and_strict_json(self):
        rows = ml.read_csv('amount,kind\n1,A\n1,A\n,A\nInfinity,B\n')
        report = ml.eda(rows)
        self.assertEqual(report['duplicates'], 1)
        self.assertEqual(report['columns'][0]['missing'], 2)
        json.dumps(report, allow_nan=False)
        self.assertEqual(ml.clean_json({'value': float('-inf'), 'label': 'Infinity NaN'}),
                         {'value': None, 'label': 'Infinity NaN'})

    def test_classification_is_reproducible_persistent_and_handles_unknowns(self):
        data = ml.dataset('Test', sample_rows(), 'test')
        run = fit(data)
        second = fit(data)
        self.assertEqual(run['metrics'], second['metrics'])
        self.assertEqual(run['train_rows'] + run['validation_rows'] + run['test_rows'], 80)
        self.assertEqual(run['preparation']['fit_scope'], 'training_only')
        self.assertEqual(len(run['candidates']), 2)
        self.assertTrue(run['eligible'])
        restored = json.loads(json.dumps(run))
        result = ml.predict(restored, [{'signal': 75, 'protocol': 'https'}, {'signal': None, 'protocol': 'new'}])
        self.assertEqual(result['results'][0]['prediction'], 'Alta')
        self.assertTrue(result['results'][1]['requires_review'])
        self.assertEqual(result['results'][1]['unseen_categories'], ['protocol'])
        json.dumps(result, allow_nan=False)

    def test_regression_metrics_and_human_review(self):
        rows = [{'x': str(i), 'kind': 'A', 'outcome': str(2 * i + 5)} for i in range(80)]
        run = fit(ml.dataset('Regression', rows, 'test'), target='outcome',
                  features=['x', 'kind'], task='regression')
        self.assertGreater(run['metrics']['r2'], .95)
        self.assertTrue(run['eligible'])
        result = ml.predict(run, [{'x': 20, 'kind': 'A'}])['results'][0]
        self.assertAlmostEqual(result['prediction'], 45, delta=1)
        self.assertIsNone(result['confidence'])
        self.assertTrue(result['requires_review'])

    def test_rejects_target_leakage_conflicting_labels_and_small_data(self):
        data = ml.dataset('Test', sample_rows(), 'test')
        with self.assertRaises(ValueError):
            fit(data, features=['severity'])
        bad = copy.deepcopy(data)
        bad['rows'].append(bad['rows'][0] | {'severity': 'Alta'})
        with self.assertRaisesRegex(ValueError, 'contradictorias'):
            fit(bad)
        with self.assertRaisesRegex(ValueError, '20 filas'):
            fit(ml.dataset('Small', sample_rows(10), 'test'))

    def test_predict_rejects_invalid_numeric_schema_and_version(self):
        run = fit(ml.dataset('Test', sample_rows(), 'test'))
        for row in ({'signal': 'oops', 'protocol': 'http'}, {'signal': 1},
                    {'signal': float('inf'), 'protocol': 'http'}):
            with self.subTest(row=row), self.assertRaises(ValueError):
                ml.predict(run, [row])
        run['versions']['sklearn'] = '0.0'
        with self.assertRaisesRegex(ValueError, 'versión'):
            ml.predict(run, [{'signal': 1, 'protocol': 'http'}])

    def test_duplicates_removed_before_split_and_group_not_a_feature(self):
        data = ml.dataset('Repeated', sample_rows() * 2, 'test')
        run = fit(data)
        self.assertEqual(run['preparation']['duplicate_inputs_removed'], 80)
        self.assertEqual(run['train_rows'] + run['validation_rows'] + run['test_rows'], 80)
        rows = [r | {'asset_group': str(i % 20)} for i, r in enumerate(sample_rows())]
        grouped = ml.dataset('Grouped', rows, 'test', 'asset_group')
        with self.assertRaisesRegex(ValueError, 'agrupación'):
            fit(grouped, features=['signal', 'asset_group'])
        result = fit(grouped)
        self.assertEqual(result['group_column'], 'asset_group')
        partitions=[{rows[i]['asset_group'] for i in result['split'][name]} for name in ('train_indices','validation_indices','test_indices')]
        self.assertFalse(partitions[0] & partitions[1] or partitions[0] & partitions[2] or partitions[1] & partitions[2])


if __name__ == '__main__':
    unittest.main()
