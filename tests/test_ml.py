import unittest
from dataclasses import replace
from quantlab.ml import (SAMPLE, ASSETS, read_series, align_returns, examples, scale_fit,
                         transform, fit_linear, dot, sigmoid, folds, evaluate, metrics, Example)


class MLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.quality = align_returns(read_series(SAMPLE,ASSETS))
        cls.rows = examples(cls.records)

    def test_real_data_and_target(self):
        self.assertEqual(self.quality['input_dates'],521)
        self.assertGreater(len(self.rows),400)
        first = self.rows[0]
        future = next(r for r in self.records if r['end']==first.label_date)
        self.assertEqual(first.y,future['EUR_USD_return'])
        self.assertLess(first.as_of,first.label_date)

    def test_no_future_features(self):
        rows = [dict(r) for r in self.records]
        first = self.rows[0]
        index = next(i for i,r in enumerate(rows) if r['end']==first.label_date)
        rows[index]['EUR_USD_return'] += .123
        updated = examples(rows)[0]
        self.assertEqual(updated.x,first.x)
        self.assertNotEqual(updated.y,first.y)

    def test_scaler(self):
        scaler = scale_fit([(1,2),(3,2),(5,2)])
        self.assertEqual(transform((3,2),scaler),(1,0,0))
        self.assertEqual(transform((5,2),scaler),(1,1,0))

    def test_gradient_descent(self):
        xs = [(1,-1),(1,0),(1,1)]
        w = fit_linear(xs,[-1,1,3],penalty=0)
        self.assertAlmostEqual(dot((1,1),w),3,places=4)
        c = fit_linear(xs,[0,0,1],logistic=True)
        self.assertLess(sigmoid(dot((1,-1),c)),sigmoid(dot((1,1),c)))

    def test_train_label_boundary_and_coverage(self):
        pairs = list(folds(self.rows,160,20))
        all_test = []
        for train,test in pairs:
            self.assertGreaterEqual(len(train),160)
            self.assertLess(max(r.label_date for r in train),test[0].as_of)
            all_test.extend(r.as_of for r in test)
        self.assertEqual(all_test,sorted(set(all_test)))

    def test_prefix_invariant(self):
        small = self.rows[:55]
        pred,audit = evaluate(small,30,10)
        future = [replace(r,y=r.y+.2) if r.as_of >= small[-1].as_of else r for r in self.rows[:65]]
        changed,_ = evaluate(future,30,10)
        self.assertEqual(pred[0],changed[0])
        self.assertLess(audit[0]['last_train_label'],audit[0]['first_test_as_of'])

    def test_metrics_perfect_prediction(self):
        rows = [{'actual':1,'zero_forecast':0,'ridge':1,'prior_probability':.5,'logistic_probability':1},
                {'actual':-1,'zero_forecast':0,'ridge':-1,'prior_probability':.5,'logistic_probability':0}]
        result = metrics(rows)
        self.assertEqual(result['regression']['ridge']['rmse'],0)
        self.assertEqual(result['regression']['ridge']['r2_vs_zero'],1)
        self.assertEqual(result['classification']['logistic_probability']['brier'],0)

    def test_reject_short_history(self):
        with self.assertRaises(ValueError):
            list(folds(self.rows[:20],30,10))


if __name__=='__main__':
    unittest.main()
