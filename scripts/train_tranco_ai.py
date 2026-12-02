"""CRISP-DM experiment: predict 14-day reentry using first-absence information only."""
import csv
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                             f1_score, precision_recall_curve, precision_score,
                             recall_score, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'datasets/tranco'
OUT = ROOT/'backend/app/data/tranco'
FEATURES = ['previous_rank', 'onset_rank_capped', 'rank_delta', 'absent_top200k']

def features(previous, onset):
    return [previous, onset, onset-previous, int(onset==200001)]

def metrics(y, probability, threshold):
    prediction = probability >= threshold
    return {'n':len(y), 'positives':int(sum(y)), 'prevalence':float(np.mean(y)),
            'average_precision':float(average_precision_score(y, probability)),
            'roc_auc':float(roc_auc_score(y, probability)),
            'brier':float(brier_score_loss(y, probability)),
            'precision':float(precision_score(y,prediction,zero_division=0)),
            'recall':float(recall_score(y,prediction,zero_division=0)),
            'f1':float(f1_score(y,prediction,zero_division=0)),
            'confusion_matrix':confusion_matrix(y,prediction,labels=[0,1]).tolist()}

def main():
    sources=list(csv.DictReader((DATA/'sources.csv').open(encoding='utf-8')))
    ranks=[]
    for source in sources:
        p=DATA/'tranco200'/f"{source['date']}.csv"
        if hashlib.sha256(p.read_bytes()).hexdigest()!=source['sha256']:
            raise ValueError('Input hash mismatch: '+str(p))
        rows=list(csv.reader(p.open(encoding='utf-8-sig',newline='')))
        assert [int(r) for r,d in rows]==list(range(1,200001))
        week={d.lower():int(r) for r,d in rows}
        assert len(week)==200000
        ranks.append(week)
    cohorts=[{d for d,r in week.items() if r<=100000} for week in ranks]
    episodes=[]
    for t in range(1,8):
        for domain in sorted(cohorts[t-1]-cohorts[t]):
            previous=ranks[t-1][domain]; onset=ranks[t].get(domain,200001)
            episodes.append(dict(domain=domain,onset=sources[t]['date'],label_available=sources[t+2]['date'],
                                 **dict(zip(FEATURES,features(previous,onset))),
                                 reentry_14d=int(domain in cohorts[t+1] or domain in cohorts[t+2])))
    frame=pd.DataFrame(episodes)
    assert len(frame)==21194 and frame.reentry_14d.sum()==4317
    # Entire weeks are embargoed so outcome windows end before next split begins.
    train=frame[frame.onset<='2025-10-20'].copy()
    seen_train=set(train.domain)
    val_all=frame[frame.onset=='2025-11-03']
    validation=val_all[~val_all.domain.isin(seen_train)].copy()
    seen_val=set(validation.domain)
    test_all=frame[frame.onset=='2025-11-17']
    test=test_all[~test_all.domain.isin(seen_train|seen_val)].copy()
    assert train.label_available.max()<=validation.onset.min()
    assert validation.label_available.max()<=test.onset.min()
    assert not (set(train.domain)&set(validation.domain) or set(train.domain)&set(test.domain) or set(validation.domain)&set(test.domain))
    for group in (train,validation,test):assert group.reentry_14d.nunique()==2
    frame['split']='embargo_or_repeated_domain'
    for name,group in [('train',train),('validation',validation),('test',test)]:frame.loc[group.index,'split']=name
    frame.to_csv(DATA/'episodes.csv',index=False,lineterminator='\n')
    candidates={
        'logistic_regression':make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000,random_state=42)),
        'hist_gradient_boosting':HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,learning_rate=0.1,early_stopping=False,random_state=42),
    }
    X=train[FEATURES]; y=train.reentry_14d
    validation_results={}
    for name,model in candidates.items():
        model.fit(X,y)
        probability=model.predict_proba(validation[FEATURES])[:,1]
        validation_results[name]=metrics(validation.reentry_14d,probability,0.5)
    selected=max(candidates,key=lambda name:validation_results[name]['average_precision'])
    model=candidates[selected]
    val_probability=model.predict_proba(validation[FEATURES])[:,1]
    precision,recall,thresholds=precision_recall_curve(validation.reentry_14d,val_probability)
    scores=2*precision[:-1]*recall[:-1]/np.maximum(precision[:-1]+recall[:-1],1e-12)
    threshold=float(thresholds[int(np.argmax(scores))])
    # Test remains untouched during model/threshold selection. Do not refit on validation.
    probability=model.predict_proba(test[FEATURES])[:,1]
    baseline=DummyClassifier(strategy='prior').fit(X,y)
    base_probability=baseline.predict_proba(test[FEATURES])[:,1]
    evaluation=metrics(test.reentry_14d,probability,threshold)
    baseline_results=metrics(test.reentry_14d,base_probability,0.5)
    predictions=test[['domain','onset','reentry_14d']].copy()
    predictions['probability_reentry_14d']=probability
    predictions['predicted_reentry_14d']=(probability>=threshold).astype(int)
    predictions.to_csv(DATA/'test_predictions.csv',index=False,lineterminator='\n')
    OUT.mkdir(parents=True,exist_ok=True)
    joblib.dump({'pipeline':model,'features':FEATURES,'threshold':threshold},OUT/'reentry_model.joblib')
    report={
        'task':'Predict reentry into top 100000 within 14 days at first absence',
        'target':'reentry_14d', 'features':FEATURES,'seed':42,
        'versions':{'python':__import__('platform').python_version(),'sklearn':sklearn.__version__,'numpy':np.__version__,'pandas':pd.__version__},
        'input_rows':2000000,'episodes':21194,'positives':4317,
        'eda':{'feature_summary':frame[FEATURES].describe().round(6).to_dict(),
               'missing_cells':int(frame.isna().sum().sum()),
               'weeks':frame.groupby('onset').reentry_14d.agg(['size','sum','mean']).reset_index().to_dict(orient='records')},
        'splits':{name:{'n':len(group),'positives':int(group.reentry_14d.sum()),'onset_min':group.onset.min(),'onset_max':group.onset.max(),'labels_until':group.label_available.max(),'unique_domains':group.domain.nunique()} for name,group in [('train',train),('validation',validation),('test',test)]},
        'excluded_validation_repeated_domains':len(val_all)-len(validation),
        'excluded_test_repeated_domains':len(test_all)-len(test),
        'excluded_total':int((frame.split=='embargo_or_repeated_domain').sum()),
        'split_protocol':'Training Oct 6–20; embargo Oct 27; validation Nov 3; embargo Nov 10; test Nov 17. Exclude domains previously used. Outcomes available by next decision date; rolling 30-day source windows still overlap.',
        'validation_candidates_at_0_5':validation_results,
        'selection':'Highest validation average precision; threshold maximizes validation F1; test used once after selection.',
        'selected_model':selected,'threshold':threshold,'test':evaluation,'baseline_test':baseline_results,
        'model_sha256':hashlib.sha256((OUT/'reentry_model.joblib').read_bytes()).hexdigest(),
        'episodes_sha256':hashlib.sha256((DATA/'episodes.csv').read_bytes()).hexdigest(),
        'test_predictions_sha256':hashlib.sha256((DATA/'test_predictions.csv').read_bytes()).hexdigest(),
        'crisp_dm':[
            {'phase':'business_understanding','result':'Support review of ranking exits by estimating short-term reentry; no automatic asset retirement.'},
            {'phase':'data_understanding','result':'Verify ten SHA-256 files; EDA of 21194 episodes and class prevalence by week.'},
            {'phase':'data_preparation','result':'Four onset-only numeric features; rank beyond observed depth encoded 200001; temporal embargo and domain exclusion.'},
            {'phase':'modeling','result':'Fit standardized logistic regression and histogram gradient boosting using training only.'},
            {'phase':'evaluation','result':'Select on validation AP and F1; report test AP, ROC AUC, Brier, precision, recall, F1 and confusion matrix with prior baseline.'},
            {'phase':'deployment','result':'Local inference API feeds primary React and Streamlit engine. Hosting and GitHub are prepared, unpublished.'}],
        'limitations':['One final test week and a small validation cohort; no external validation.',
                       'Rankings use overlapping 30-day windows; temporal dependence remains.',
                       'Reentry is not vulnerability, incident, asset ownership or organizational retirement.',
                       'Threshold optimizes statistical F1, not validated operator cost.',
                       'No claim of model probability calibration or prospective production benefit.']}
    for p in (DATA/'ai_report.json',OUT/'ai_report.json'):
        p.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    # A bounded historical replay sample for the operational UI; actual test predictions, no fake labels.
    examples=predictions.head(100).to_dict(orient='records')
    (OUT/'test_examples.json').write_text(json.dumps(examples,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('selected_model','threshold','splits','test','baseline_test')},indent=2))

if __name__=='__main__':main()
