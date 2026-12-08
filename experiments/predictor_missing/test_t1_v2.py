"""Regression checks for restricted views and grouped fitting."""
import unittest

import numpy as np

from t1_v2_intake import date_interval, projected_sections, read, OUT
from t1_v2_models import fit_calibrated, fitted_positive, logit_col, positive


class T1V2Tests(unittest.TestCase):
    def test_temporal_proxy_and_roles(self):
        sections, removed = projected_sections({
            "radiology_report": "Post-biopsy note. PI-RADS 4.",
            "psa_trend": [{"date":"2020-01-02","val":3}, {"date":"unknown","val":4},
                          {"date":"2020-02-02","val":12}],
            "pathology_report":"not within the source view",
        },date_interval("2020-01-05"))
        self.assertEqual(list(sections),["psa_trend"])
        self.assertEqual([r["val"] for r in sections["psa_trend"]],[3,4])
        self.assertEqual(removed["psa_trend_after_encounter_proxy_excluded"],1)
        self.assertEqual(removed["radiology_role_excluded"],1)

    def test_held_out_labels_never_change_their_predictions(self):
        group = np.repeat(np.arange(12),2)
        x = np.c_[np.arange(24),np.repeat(np.nan,24)]
        label = np.tile([0,1],12)
        train,test = np.arange(18),np.arange(18,24)
        altered = label.copy()
        altered[test] = 1-altered[test]
        for arm in ("lr_train_median","hgb_native_nan"):
            def calculate(target):
                fit, cal = fit_calibrated(arm,x,x,target,group,train)
                return positive(cal,logit_col(fitted_positive(fit,x[test])))
            np.testing.assert_array_equal(calculate(label),calculate(altered))

    def test_private_projection_schema_and_fold_scope(self):
        a = read(OUT/"case_rag_projection.json")
        rows = read(OUT/"fold_map.json")["rows"]
        self.assertEqual([i["slot"] for i in a["rows"]],[r["slot"] for r in rows])
        self.assertEqual(len({r["group"] for r in rows}),91)
        for item in a["rows"]:
            self.assertEqual(set(item),{"slot","views"})
            self.assertEqual(set(item["views"]),{"b0","b1","b2","b3"})
            self.assertEqual(set(item["views"]["b0"]["main"]),{"age"})


if __name__=="__main__":
    unittest.main()
